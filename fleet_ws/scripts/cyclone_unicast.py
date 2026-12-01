#!/usr/bin/env python3
"""Gera a configuração do CycloneDDS com o robô como peer unicast.

Na rede do TurtleBot4 do CIn, a descoberta do DDS por multicast não chega do
robô ao PC (diagnóstico de 19/11/2026: ping e `ros2 multicast` funcionam, mas
`ros2 topic list` no PC só mostra /parameter_events e /rosout). Com unicast
configurado nos dois lados, o PC recebe os tópicos /tb1/...

Este script cuida do lado do PC. A partir do ROBOT_IP, ele descobre o IP do
PC na rota até o robô (`ip route get` → `src`, ou PC_IP), escreve um XML com
esse IP como interface e o robô (mais ROBOT_PEERS) como peer, e imprime o
caminho do arquivo. O docker/entrypoint.sh o chama quando ROBOT_IP está
definido e o middleware é o CycloneDDS.

O lado do robô é manual: o IP do PC tem de estar em <Peers> no
/etc/turtlebot4/cyclonedds_rpi.xml (ver docs/ufpe/robo_real_unicast.md).

Variáveis de ambiente:
  ROBOT_IP          peer principal (obrigatório no CLI se não passado como arg)
  PC_IP             força o endereço da NetworkInterface (senão: rota até o robô)
  ROBOT_PEERS       peers extras, separados por vírgula
  ROBOT_UNICAST     false desliga a geração (alias: ROBOT_DDS_UNICAST)
  ROBOT_DISABLE_MULTICAST  true → AllowMulticast false (padrão: multicast ligado)
  CYCLONEDDS_URI    se já estiver definido à mão, entrypoint/robot_link respeitam

Uso:
  python3 cyclone_unicast.py 192.168.50.11            # escreve e imprime o caminho
  python3 cyclone_unicast.py 192.168.50.11 --print    # só mostra o XML
  python3 cyclone_unicast.py --from-env               # usa ROBOT_IP / PC_IP / ROBOT_PEERS
"""
from __future__ import annotations

import argparse
import ipaddress
import os
import re
import socket
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import List, Optional, Sequence

DEFAULT_OUT = "/tmp/fleet_cyclonedds_robot.xml"
# Cyclone escuta a descoberta unicast em 7410 + 2 × índice; com "auto", cada
# processo pega o primeiro índice livre até este limite (o Nav2 no PC abre
# vários processos).
MAX_PARTICIPANT_INDEX = 100

_FALSEY = frozenset({"false", "0", "no", "off"})
_TRUTHY = frozenset({"true", "1", "yes", "on"})


def _normalize_ip(value: str) -> str:
    return str(ipaddress.ip_address(value.strip()))


def parse_peers(raw: Optional[str]) -> List[str]:
    """Lista de IPs a partir de ROBOT_PEERS (vírgula/espaço). Ignora vazios."""
    if not raw:
        return []
    peers: List[str] = []
    for part in re.split(r"[,;\s]+", raw.strip()):
        if not part:
            continue
        peers.append(_normalize_ip(part))
    return peers


def unicast_enabled(env: Optional[dict] = None) -> bool:
    """True salvo se ROBOT_UNICAST ou ROBOT_DDS_UNICAST pedirem desligar."""
    env = env if env is not None else os.environ
    for key in ("ROBOT_UNICAST", "ROBOT_DDS_UNICAST"):
        raw = (env.get(key) or "").strip().lower()
        if raw in _FALSEY:
            return False
    return True


def multicast_disabled(env: Optional[dict] = None) -> bool:
    """Opt-in: só desliga multicast se ROBOT_DISABLE_MULTICAST for verdadeiro."""
    env = env if env is not None else os.environ
    return (env.get("ROBOT_DISABLE_MULTICAST") or "").strip().lower() in _TRUTHY


def local_ip_from_route(robot_ip: str) -> Optional[str]:
    """IP local na rota até o robô via `ip route get <ip>` (campo src)."""
    try:
        out = subprocess.check_output(
            ["ip", "route", "get", robot_ip],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=2,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    # Ex.: "192.168.50.11 dev wlan0 src 192.168.50.102 uid 1000"
    m = re.search(r"\bsrc\s+(\S+)", out)
    if not m:
        return None
    ip = m.group(1)
    try:
        ip = _normalize_ip(ip)
    except ValueError:
        return None
    return None if ip.startswith("127.") else ip


def local_ip_from_socket(robot_ip: str) -> Optional[str]:
    """Fallback: UDP connect só escolhe a rota (não manda pacote)."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect((robot_ip, 7400))
            ip = s.getsockname()[0]
    except OSError:
        return None
    return None if ip.startswith("127.") or ip == "0.0.0.0" else ip


def local_ip_for(robot_ip: str, pc_ip: Optional[str] = None) -> Optional[str]:
    """IP deste PC na rede do robô: PC_IP, senão `ip route get`, senão socket."""
    if pc_ip:
        try:
            return _normalize_ip(pc_ip)
        except ValueError as exc:
            raise ValueError(f"PC_IP inválido: '{pc_ip}'") from exc
    return local_ip_from_route(robot_ip) or local_ip_from_socket(robot_ip)


def build_xml(
    robot_ip: str,
    local_ip: Optional[str],
    extra_peers: Optional[Sequence[str]] = None,
    *,
    disable_multicast: bool = False,
) -> str:
    """XML do Cyclone: interface do PC (se conhecida), peers e índice automático.

    O multicast continua ligado por padrão (não seta AllowMulticast), então os
    processos do próprio PC continuam se achando como antes.
    """
    peers: List[str] = [_normalize_ip(robot_ip)]
    for peer in extra_peers or ():
        p = _normalize_ip(peer)
        if p not in peers:
            peers.append(p)

    general_parts: List[str] = []
    if local_ip:
        local_ip = _normalize_ip(local_ip)
        general_parts.append(
            f'<Interfaces><NetworkInterface address="{local_ip}"/></Interfaces>'
        )
    if disable_multicast:
        general_parts.append("<AllowMulticast>false</AllowMulticast>")
    general = f"<General>{''.join(general_parts)}</General>" if general_parts else ""

    peer_xml = "".join(f'<Peer address="{p}"/>' for p in peers)
    return (
        "<CycloneDDS><Domain>"
        f"{general}"
        "<Discovery>"
        f"<Peers>{peer_xml}</Peers>"
        "<ParticipantIndex>auto</ParticipantIndex>"
        f"<MaxAutoParticipantIndex>{MAX_PARTICIPANT_INDEX}</MaxAutoParticipantIndex>"
        "</Discovery>"
        "</Domain></CycloneDDS>\n"
    )


def write_xml(
    robot_ip: str,
    out: str = DEFAULT_OUT,
    *,
    pc_ip: Optional[str] = None,
    extra_peers: Optional[Sequence[str]] = None,
    disable_multicast: bool = False,
) -> tuple[str, Optional[str], List[str]]:
    """Escreve o XML e devolve (caminho, interface, peers)."""
    local = local_ip_for(robot_ip, pc_ip)
    peers = [_normalize_ip(robot_ip)]
    for peer in extra_peers or ():
        p = _normalize_ip(peer)
        if p not in peers:
            peers.append(p)
    Path(out).write_text(
        build_xml(robot_ip, local, peers[1:], disable_multicast=disable_multicast),
        encoding="utf-8",
    )
    return out, local, peers


def write_from_env(
    env: Optional[dict] = None,
    out: str = DEFAULT_OUT,
    robot_ip: Optional[str] = None,
) -> Optional[tuple[str, Optional[str], List[str]]]:
    """Gera o XML a partir do ambiente. None se unicast desligado ou sem ROBOT_IP."""
    env = env if env is not None else os.environ
    if not unicast_enabled(env):
        return None
    ip = (robot_ip or env.get("ROBOT_IP") or "").strip()
    if not ip:
        return None
    return write_xml(
        ip,
        out=out,
        pc_ip=(env.get("PC_IP") or "").strip() or None,
        extra_peers=parse_peers(env.get("ROBOT_PEERS")),
        disable_multicast=multicast_disabled(env),
    )


def describe_uri(uri: str) -> dict:
    """Extrai interface e peers de um CYCLONEDDS_URI=file://... para o preflight."""
    info = {"uri": uri, "interface": None, "peers": [], "path": None}
    path = uri
    if path.startswith("file://"):
        path = path[len("file://"):]
    info["path"] = path
    if not path or not Path(path).is_file():
        return info
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError:
        return info
    iface = root.find("Domain/General/Interfaces/NetworkInterface")
    if iface is not None:
        info["interface"] = iface.get("address")
    info["peers"] = [
        p.get("address")
        for p in root.findall("Domain/Discovery/Peers/Peer")
        if p.get("address")
    ]
    return info


def main(argv: Optional[list] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("robot_ip", nargs="?", help="IP do robô (ou use --from-env)")
    ap.add_argument("--from-env", action="store_true",
                    help="lê ROBOT_IP, PC_IP, ROBOT_PEERS do ambiente")
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--pc-ip", default=None, help="força NetworkInterface (senão PC_IP/rota)")
    ap.add_argument("--peers", default=None, help="peers extras, vírgula (senão ROBOT_PEERS)")
    ap.add_argument("--disable-multicast", action="store_true",
                    help="seta AllowMulticast false (opt-in)")
    ap.add_argument("--print", action="store_true", help="só mostra o XML, sem gravar")
    args = ap.parse_args(argv)

    robot_ip = args.robot_ip
    if args.from_env:
        if not unicast_enabled():
            print("[cyclone_unicast] ROBOT_UNICAST=false — não gerando XML", file=sys.stderr)
            return 0
        robot_ip = robot_ip or (os.environ.get("ROBOT_IP") or "").strip()
    if not robot_ip:
        print("[cyclone_unicast] informe o IP do robô ou use --from-env com ROBOT_IP",
              file=sys.stderr)
        return 2

    try:
        _normalize_ip(robot_ip)
    except ValueError:
        print(f"[cyclone_unicast] ROBOT_IP inválido: '{robot_ip}'", file=sys.stderr)
        return 2

    pc_ip = args.pc_ip or (os.environ.get("PC_IP") or "").strip() or None
    try:
        extra = parse_peers(args.peers if args.peers is not None else os.environ.get("ROBOT_PEERS"))
        local_ip = local_ip_for(robot_ip.strip(), pc_ip)
    except ValueError as exc:
        print(f"[cyclone_unicast] {exc}", file=sys.stderr)
        return 2

    disable_mc = args.disable_multicast or multicast_disabled()
    xml = build_xml(robot_ip, local_ip, extra, disable_multicast=disable_mc)
    if args.print:
        sys.stdout.write(xml)
        return 0

    Path(args.out).write_text(xml, encoding="utf-8")
    peers = [_normalize_ip(robot_ip)] + [p for p in extra if p != _normalize_ip(robot_ip)]
    where = local_ip or "interface escolhida pelo Cyclone (PC ainda sem rota até o robô)"
    print(f"[cyclone_unicast] peers {', '.join(peers)}, PC {where}", file=sys.stderr)
    print(args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
