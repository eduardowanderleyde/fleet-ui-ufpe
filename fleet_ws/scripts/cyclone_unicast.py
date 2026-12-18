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

Campo (1/12/2026): tcpdump mostrou DDS unicast nos dois sentidos, mas SEDP/
dados grandes (~8 KiB) fragmentados em IP sobre Wi-Fi e descoberta falhou.
Por isso o XML do PC limita MaxMessageSize/FragmentSize abaixo do MTU
(opt-out: ROBOT_DDS_SMALL_MSG=false) e seta DontRoute true (manual TurtleBot4
/ Create3: locators usb0 192.168.186.x; opt-out ROBOT_DDS_DONTROUTE=false).

O lado do robô é manual: o IP do PC tem de estar em <Peers> no
/etc/turtlebot4/cyclonedds_rpi.xml (ver docs/ufpe/robo_real_unicast.md).

Variáveis de ambiente:
  ROBOT_IP          peer principal (obrigatório no CLI se não passado como arg)
  PC_IP             força o endereço da NetworkInterface (senão: rota até o robô)
  ROBOT_PEERS       peers extras, separados por vírgula
  ROBOT_UNICAST     false desliga a geração (alias: ROBOT_DDS_UNICAST)
  ROBOT_DISABLE_MULTICAST  true → AllowMulticast false (padrão: multicast ligado)
  ROBOT_DDS_SMALL_MSG      false desliga MaxMessageSize/FragmentSize (padrão: ligado)
  ROBOT_DDS_MAX_MSG        MaxMessageSize (padrão: 1400B); FragmentSize fica 1300B
  ROBOT_DDS_DONTROUTE      false desliga DontRoute (padrão: true — manual TB4)
  ROBOT_DDS_TRACE          1/true → Tracing Verbosity fine em /tmp/fleet_dds/cdds.log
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
from typing import List, Optional, Sequence, Tuple

DEFAULT_OUT = "/tmp/fleet_cyclonedds_robot.xml"
# Cyclone escuta a descoberta unicast em 7410 + 2 × índice; com "auto", cada
# processo pega o primeiro índice livre até este limite (o Nav2 no PC abre
# vários processos).
MAX_PARTICIPANT_INDEX = 100

# Cyclone 0.10 / Humble (ros-humble-rmw-cyclonedds-cpp): General/MaxMessageSize
# e General/FragmentSize existem e aceitam unidade explícita (B). Valores
# abaixo do MTU evitam fragmentação IP sobre Wi-Fi (teste de campo 1/12/2026).
DEFAULT_MAX_MESSAGE_SIZE = "1400B"
DEFAULT_FRAGMENT_SIZE = "1300B"
# /tmp/fleet_dds é montado como volume no docker-compose.robot.yml — o time lê
# /tmp/fleet_dds/cdds.log no host após ROBOT_DDS_TRACE=1.
DEFAULT_TRACE_FILE = "/tmp/fleet_dds/cdds.log"

_FALSEY = frozenset({"false", "0", "no", "off"})
_TRUTHY = frozenset({"true", "1", "yes", "on"})
_ALLOW_MULTICAST_MODES = frozenset({"false", "true", "default", "spdp", "asm", "ssm"})
_SIZE_RE = re.compile(r"^(\d+)\s*([kKmMgG]?i?[bB])$")


def _normalize_ip(value: str) -> str:
    return str(ipaddress.ip_address(value.strip()))


def normalize_size(value: str, *, default: str = DEFAULT_MAX_MESSAGE_SIZE) -> str:
    """Normaliza tamanho Cyclone (ex.: '1400', '1400B', '1400 B') → '1400B'."""
    raw = (value or "").strip() or default
    compact = raw.replace(" ", "")
    if compact.isdigit():
        compact = f"{compact}B"
    m = _SIZE_RE.match(compact)
    if not m:
        raise ValueError(
            f"tamanho inválido '{value}' (use ex.: 1400B — Cyclone 0.10 exige unidade)"
        )
    return f"{m.group(1)}{m.group(2).upper().replace('IB', 'iB')}"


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


def allow_multicast_mode(env: Optional[dict] = None) -> Optional[str]:
    """Valor explícito para <AllowMulticast> (ex.: 'spdp', 'false') ou None (padrão).

    Achado de campo no CIn-UFPE (18/12/2026):
    - padrão (multicast ligado): RPi envia /tb1/scan em multicast 239.255.0.1 e o AP
      TP-Link descarta pacotes grandes (~0 Hz na VM).
    - false (ROBOT_DISABLE_MULTICAST=true): /tb1/scan chega a ~6.8 Hz, mas a base
      Create 3 (porta efêmera 47030) depende de SPDP multicast e some (/tb1/odom 0 Hz).
    - spdp (ROBOT_DDS_ALLOW_MULTICAST=spdp): mantém SPDP multicast para descoberta
      e força todos os dados em unicast (/tb1/scan 6.8 Hz + /tb1/odom 19.6 Hz juntos).
    """
    env = env if env is not None else os.environ
    raw = (env.get("ROBOT_DDS_ALLOW_MULTICAST") or "").strip().lower()
    if raw:
        if raw not in _ALLOW_MULTICAST_MODES:
            raise ValueError(
                f"ROBOT_DDS_ALLOW_MULTICAST inválido: '{raw}' (use spdp, false, true, default, asm ou ssm)"
            )
        return raw
    raw_dis = (env.get("ROBOT_DISABLE_MULTICAST") or "").strip().lower()
    if raw_dis == "spdp":
        return "spdp"
    if raw_dis in _TRUTHY:
        return "false"
    return None


def small_msg_enabled(env: Optional[dict] = None) -> bool:
    """Padrão ligado; ROBOT_DDS_SMALL_MSG=false desliga MaxMessageSize/FragmentSize."""
    env = env if env is not None else os.environ
    raw = (env.get("ROBOT_DDS_SMALL_MSG") or "").strip().lower()
    if raw in _FALSEY:
        return False
    return True


def dont_route_enabled(env: Optional[dict] = None) -> bool:
    """Padrão ligado (manual TB4/Create3); ROBOT_DDS_DONTROUTE=false desliga."""
    env = env if env is not None else os.environ
    raw = (env.get("ROBOT_DDS_DONTROUTE") or "").strip().lower()
    if raw in _FALSEY:
        return False
    return True


def trace_enabled(env: Optional[dict] = None) -> bool:
    """Opt-in: ROBOT_DDS_TRACE=1/true adiciona Tracing fine → /tmp/fleet_dds/cdds.log."""
    env = env if env is not None else os.environ
    return (env.get("ROBOT_DDS_TRACE") or "").strip().lower() in _TRUTHY


def max_message_size(env: Optional[dict] = None) -> str:
    """ROBOT_DDS_MAX_MSG ou DEFAULT_MAX_MESSAGE_SIZE (normalizado)."""
    env = env if env is not None else os.environ
    return normalize_size(env.get("ROBOT_DDS_MAX_MSG") or DEFAULT_MAX_MESSAGE_SIZE)


def fragment_size_for(max_msg: str) -> str:
    """FragmentSize padrão 1300B, ou 100B abaixo do MaxMessageSize se este for menor."""
    m = _SIZE_RE.match(max_msg.replace(" ", ""))
    if not m:
        return DEFAULT_FRAGMENT_SIZE
    unit = m.group(2).upper().replace("IB", "iB")
    # Só ajustamos automaticamente para unidade B (caso típico Wi-Fi/MTU).
    if unit != "B":
        return DEFAULT_FRAGMENT_SIZE
    max_bytes = int(m.group(1))
    default_frag = int(_SIZE_RE.match(DEFAULT_FRAGMENT_SIZE).group(1))
    frag = min(default_frag, max(1025, max_bytes - 100))
    return f"{frag}B"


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
    allow_multicast: Optional[str] = None,
    small_msg: bool = True,
    max_msg: str = DEFAULT_MAX_MESSAGE_SIZE,
    fragment_size: Optional[str] = None,
    dont_route: bool = True,
    trace: bool = False,
    trace_file: str = DEFAULT_TRACE_FILE,
) -> str:
    """XML do Cyclone: interface do PC (se conhecida), peers e índice automático.

    O multicast continua ligado por padrão (não seta AllowMulticast), então os
    processos do próprio PC continuam se achando como antes.

    Com small_msg=True (padrão), limita MaxMessageSize/FragmentSize para caber
    no MTU e evitar fragmentação IP sobre Wi-Fi (Cyclone 0.10 / Humble).

    DontRoute true (padrão, manual TurtleBot4 Simple Discovery / Create3): o
    robô anuncia locators usb0 (192.168.186.x) inalcançáveis do PC; DontRoute
    evita que o kernel roteie mal esses pacotes. Opt-out: ROBOT_DDS_DONTROUTE=false.
    Fixar General/Interfaces no PC_IP evita o PC anunciar outra NIC
    (ex.: 192.168.158.x). NÃO remova usb0 no XML do robô.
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
    if dont_route:
        general_parts.append("<DontRoute>true</DontRoute>")
    mc_mode = (allow_multicast or "").strip().lower() or ("false" if disable_multicast else "")
    if mc_mode:
        if mc_mode not in _ALLOW_MULTICAST_MODES:
            raise ValueError(f"AllowMulticast inválido: '{allow_multicast}'")
        general_parts.append(f"<AllowMulticast>{mc_mode}</AllowMulticast>")
    if small_msg:
        max_norm = normalize_size(max_msg)
        frag = normalize_size(
            fragment_size or fragment_size_for(max_norm),
            default=DEFAULT_FRAGMENT_SIZE,
        )
        general_parts.append(f"<MaxMessageSize>{max_norm}</MaxMessageSize>")
        general_parts.append(f"<FragmentSize>{frag}</FragmentSize>")
    general = f"<General>{''.join(general_parts)}</General>" if general_parts else ""

    peer_xml = "".join(f'<Peer address="{p}"/>' for p in peers)
    tracing = ""
    if trace:
        tracing = (
            "<Tracing>"
            "<Verbosity>fine</Verbosity>"
            f"<OutputFile>{trace_file}</OutputFile>"
            "</Tracing>"
        )
    return (
        "<CycloneDDS><Domain>"
        f"{general}"
        "<Discovery>"
        f"<Peers>{peer_xml}</Peers>"
        "<ParticipantIndex>auto</ParticipantIndex>"
        f"<MaxAutoParticipantIndex>{MAX_PARTICIPANT_INDEX}</MaxAutoParticipantIndex>"
        "</Discovery>"
        f"{tracing}"
        "</Domain></CycloneDDS>\n"
    )


def write_xml(
    robot_ip: str,
    out: str = DEFAULT_OUT,
    *,
    pc_ip: Optional[str] = None,
    extra_peers: Optional[Sequence[str]] = None,
    disable_multicast: bool = False,
    allow_multicast: Optional[str] = None,
    small_msg: bool = True,
    max_msg: str = DEFAULT_MAX_MESSAGE_SIZE,
    dont_route: bool = True,
    trace: bool = False,
) -> Tuple[str, Optional[str], List[str]]:
    """Escreve o XML e devolve (caminho, interface, peers)."""
    local = local_ip_for(robot_ip, pc_ip)
    peers = [_normalize_ip(robot_ip)]
    for peer in extra_peers or ():
        p = _normalize_ip(peer)
        if p not in peers:
            peers.append(p)
    if trace:
        try:
            Path(DEFAULT_TRACE_FILE).parent.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
    Path(out).write_text(
        build_xml(
            robot_ip,
            local,
            peers[1:],
            disable_multicast=disable_multicast,
            allow_multicast=allow_multicast,
            small_msg=small_msg,
            max_msg=max_msg,
            dont_route=dont_route,
            trace=trace,
        ),
        encoding="utf-8",
    )
    return out, local, peers


def write_from_env(
    env: Optional[dict] = None,
    out: str = DEFAULT_OUT,
    robot_ip: Optional[str] = None,
) -> Optional[Tuple[str, Optional[str], List[str]]]:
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
        allow_multicast=allow_multicast_mode(env),
        small_msg=small_msg_enabled(env),
        max_msg=max_message_size(env),
        dont_route=dont_route_enabled(env),
        trace=trace_enabled(env),
    )


def describe_uri(uri: str) -> dict:
    """Extrai interface, peers, tamanhos, DontRoute e tracing de CYCLONEDDS_URI."""
    info = {
        "uri": uri,
        "interface": None,
        "peers": [],
        "path": None,
        "max_message_size": None,
        "fragment_size": None,
        "dont_route": None,
        "allow_multicast": None,
        "trace_file": None,
    }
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
    max_msg = root.find("Domain/General/MaxMessageSize")
    if max_msg is not None and max_msg.text:
        info["max_message_size"] = max_msg.text.strip()
    frag = root.find("Domain/General/FragmentSize")
    if frag is not None and frag.text:
        info["fragment_size"] = frag.text.strip()
    dont = root.find("Domain/General/DontRoute")
    if dont is not None and dont.text:
        info["dont_route"] = dont.text.strip().lower() == "true"
    allow_mc = root.find("Domain/General/AllowMulticast")
    if allow_mc is not None and allow_mc.text:
        info["allow_multicast"] = allow_mc.text.strip().lower()
    trace_out = root.find("Domain/Tracing/OutputFile")
    if trace_out is not None and trace_out.text:
        info["trace_file"] = trace_out.text.strip()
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
    ap.add_argument("--allow-multicast", default=None,
                    help="valor explícito de AllowMulticast (ex.: spdp, false; equiv. ROBOT_DDS_ALLOW_MULTICAST)")
    ap.add_argument("--no-small-msg", action="store_true",
                    help="não seta MaxMessageSize/FragmentSize (equiv. ROBOT_DDS_SMALL_MSG=false)")
    ap.add_argument("--no-dont-route", action="store_true",
                    help="não seta DontRoute (equiv. ROBOT_DDS_DONTROUTE=false)")
    ap.add_argument("--trace", action="store_true",
                    help="Tracing fine → /tmp/fleet_dds/cdds.log (equiv. ROBOT_DDS_TRACE=1)")
    ap.add_argument("--max-msg", default=None,
                    help=f"MaxMessageSize (padrão: {DEFAULT_MAX_MESSAGE_SIZE} ou ROBOT_DDS_MAX_MSG)")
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
        max_msg = normalize_size(
            args.max_msg if args.max_msg is not None else (os.environ.get("ROBOT_DDS_MAX_MSG") or DEFAULT_MAX_MESSAGE_SIZE)
        )
    except ValueError as exc:
        print(f"[cyclone_unicast] {exc}", file=sys.stderr)
        return 2

    disable_mc = args.disable_multicast or multicast_disabled()
    allow_mc = (args.allow_multicast or "").strip().lower() or allow_multicast_mode()
    if args.disable_multicast and not args.allow_multicast:
        allow_mc = "false"
    use_small = (not args.no_small_msg) and small_msg_enabled()
    use_dont_route = (not args.no_dont_route) and dont_route_enabled()
    use_trace = args.trace or trace_enabled()
    xml = build_xml(
        robot_ip, local_ip, extra,
        disable_multicast=disable_mc,
        allow_multicast=allow_mc,
        small_msg=use_small,
        max_msg=max_msg,
        dont_route=use_dont_route,
        trace=use_trace,
    )
    if args.print:
        sys.stdout.write(xml)
        return 0

    if use_trace:
        try:
            Path(DEFAULT_TRACE_FILE).parent.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
    Path(args.out).write_text(xml, encoding="utf-8")
    peers = [_normalize_ip(robot_ip)] + [p for p in extra if p != _normalize_ip(robot_ip)]
    where = local_ip or "interface escolhida pelo Cyclone (PC ainda sem rota até o robô)"
    sizes = f", MaxMessageSize {max_msg}" if use_small else ", small-msg off"
    route = ", DontRoute true" if use_dont_route else ", DontRoute off"
    tracing = f", Trace {DEFAULT_TRACE_FILE}" if use_trace else ""
    print(f"[cyclone_unicast] peers {', '.join(peers)}, PC {where}{sizes}{route}{tracing}",
          file=sys.stderr)
    print(args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
