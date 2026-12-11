# Descoberta DDS por unicast (TurtleBot4 × Fleet-UI)

Na Wi-Fi do TurtleBot4 do CIn, a descoberta SPDP do CycloneDDS por **multicast
não chega** entre o PC e o robô — mesmo com `ros2 multicast send/receive`
funcionando nos dois sentidos e o `ufw` inativo. Com **Peers unicast nos dois
lados**, a descoberta funciona.

Diagnóstico de campo (19/11/2026): PC `192.168.50.102`, robô `192.168.50.11`.
Unicast só no PC **não** bastou; o robô também precisa do IP do PC em
`<Peers>`.

Teste de campo (1/12/2026): unicast UDP nos **dois sentidos** (tcpdump),
container ouvindo 7400/7410, firewall off — e ainda assim
`ros2 topic list --no-daemon` sem `/tb1/*`. Pacotes UDP do robô com ~8796
bytes **fragmentados em IP** sobre Wi-Fi. Hipótese: perda de fragmentos /
SEDP grande. Mitigação no PC (automática) e no robô (manual):
`MaxMessageSize` / `FragmentSize` abaixo do MTU.

Este guia cobre o lado automático do PC (Fleet-UI) e o passo manual no robô.
Para o fluxo geral de conexão (Humble, namespace `/tb1`, checagem pré-voo), ver
[robo_real.md](robo_real.md).

## Manual oficial TurtleBot 4

O TurtleBot 4 documenta redes e descoberta DDS no user manual:

- [Networking](https://turtlebot.github.io/turtlebot4-user-manual/setup/networking.html)
  — Simple Discovery (multicast) vs Discovery Server (Fast DDS); CycloneDDS e
  FastDDS; topologia Humble (RPi no Wi-Fi).
- [Simple Discovery](https://turtlebot.github.io/turtlebot4-user-manual/setup/simple_discovery.html)
  — PC e robô no mesmo `ROS_DOMAIN_ID` / RMW; no CycloneDDS o PC precisa de um
  XML em `CYCLONEDDS_URI` (exemplo oficial `cyclonedds_pc.xml`, com
  `DontRoute` para ver tópicos do Create® 3).

O ajuste de **Peers unicast** abaixo é uma extensão prática para redes onde o
multicast SPDP falha (caso do CIn). Não substitui a configuração básica do
manual (mesmo domínio, mesmo RMW, `CYCLONEDDS_URI` no PC).

Referência CycloneDDS 0.10 (Humble): [options.md](https://github.com/eclipse-cyclonedds/cyclonedds/blob/releases/0.10.x/docs/manual/options.md)
(`General/MaxMessageSize`, `General/FragmentSize`, `Discovery/Peers`).

## Por que unicast nos dois lados?

O CycloneDDS envia anúncios SPDP para o endereço multicast e para cada
`<Peer>`. Se o multicast da descoberta DDS não atravessa a Wi-Fi do lab, cada
lado precisa listar o outro como Peer. Unicast só no PC deixa o robô sem rota
de volta para o PC na descoberta.

O robô já usa `CYCLONEDDS_URI=/etc/turtlebot4/cyclonedds_rpi.xml` (interfaces
`usb0` da base Create3 e `wlan0`). **Não apague** essas interfaces — só
acrescentar Peers e, se necessário, os limites de tamanho de mensagem.

### Locators usb0, DontRoute e interface do PC

O robô anuncia locators em `usb0` (ex.: `192.168.186.x`) e `wlan0`. **Não
remova `usb0`** no XML do robô — a base Create3 depende dele. O manual
TurtleBot 4 ([Simple Discovery](https://turtlebot.github.io/turtlebot4-user-manual/setup/simple_discovery.html))
pede `<DontRoute>true</DontRoute>` no XML do **PC**, justamente porque esses
locators usb0 são inalcançáveis da Wi-Fi do notebook. O Fleet-UI gera
`DontRoute true` por padrão (`ROBOT_DDS_DONTROUTE=false` desliga).

No PC também é essencial fixar `General/Interfaces` no `PC_IP` da rede do robô
(ex.: `192.168.50.103` em `wlp0s20f3`), para não anunciar outra NIC (ex.:
`192.168.158.x`).

## Lado do PC (automático)

Com `ROBOT_IP` definido e CycloneDDS (`RMW_IMPLEMENTATION=rmw_cyclonedds_cpp`),
o `docker/entrypoint.sh` gera um XML e exporta `CYCLONEDDS_URI=file://...` para
todos os processos do modo robô (`robot-check-humble`, `robot-up-humble`,
`robot-up-humble-terminal`, `robot-dds-diag-humble`, subprocessos do
`robot_link`: mapa, AMCL, Nav2, orquestrador, rosbag).

XML equivalente ao gerado hoje (PC `192.168.50.103`, robô `192.168.50.11`):

```xml
<CycloneDDS><Domain>
  <General>
    <Interfaces><NetworkInterface address="192.168.50.103"/></Interfaces>
    <DontRoute>true</DontRoute>
    <MaxMessageSize>1400B</MaxMessageSize>
    <FragmentSize>1300B</FragmentSize>
  </General>
  <Discovery>
    <Peers><Peer address="192.168.50.11"/></Peers>
    <ParticipantIndex>auto</ParticipantIndex>
    <MaxAutoParticipantIndex>100</MaxAutoParticipantIndex>
  </Discovery>
</Domain></CycloneDDS>
```

O multicast **permanece ligado** por padrão (não setamos `AllowMulticast false`).
`MaxMessageSize` / `FragmentSize` / `DontRoute` usam nomes do Cyclone
**0.10 / Humble**.

Com `ROBOT_DDS_TRACE=1`, o XML ganha ainda:

```xml
  <Tracing>
    <Verbosity>fine</Verbosity>
    <OutputFile>/tmp/fleet_dds/cdds.log</OutputFile>
  </Tracing>
```

O `docker-compose.robot.yml` monta `/tmp/fleet_dds:/tmp/fleet_dds` entre o host
e o container (porque `network_mode: host` compartilha só a rede, não `/tmp`) —
leia no PC com `tail -f /tmp/fleet_dds/cdds.log`.

### Variáveis de ambiente

| Variável | Efeito |
|----------|--------|
| `ROBOT_IP` | Peer principal; dispara a geração do XML |
| `PC_IP` | Força o endereço da `NetworkInterface` (senão: `ip route get $ROBOT_IP` → `src`) |
| `ROBOT_PEERS` | Peers extras, separados por vírgula |
| `ROBOT_UNICAST` | `false` desliga a geração (volta ao multicast puro) |
| `ROBOT_DDS_UNICAST` | Alias legado de `ROBOT_UNICAST` |
| `ROBOT_DISABLE_MULTICAST` | `true` → opt-in: `AllowMulticast false` |
| `ROBOT_DDS_SMALL_MSG` | `false` desliga `MaxMessageSize`/`FragmentSize` (padrão: ligado) |
| `ROBOT_DDS_MAX_MSG` | `MaxMessageSize` (padrão: `1400B`); `FragmentSize` fica `1300B` |
| `ROBOT_DDS_DONTROUTE` | `false` desliga `DontRoute` (padrão: `true`, manual TB4) |
| `ROBOT_DDS_TRACE` | `1`/`true` → Tracing fine em `/tmp/fleet_dds/cdds.log` (host) |
| `ROBOT_DDS_DISCOVERY_SEC` | Espera de descoberta no preflight (padrão: `12`) |
| `CYCLONEDDS_URI` | Se já estiver definido à mão, o entrypoint **não** sobrescreve |

Gerar/inspecionar o XML à mão:

```bash
python3 fleet_ws/scripts/cyclone_unicast.py 192.168.50.11 --pc-ip 192.168.50.103 --print
python3 fleet_ws/scripts/cyclone_unicast.py 192.168.50.11 --pc-ip 192.168.50.103
```

## Lado do robô (manual, com backup)

Faça isso **uma vez por PC** que for usar o Fleet-UI (ou sempre que o IP do PC
mudar). Se o robô for compartilhado, prefira **reverter após a sessão**.

1. No PC, confira o IP na rede do robô:

   ```bash
   ip -4 addr | grep 192.168.50
   # ou: ip route get 192.168.50.11
   ```

2. No robô (`ssh ubuntu@192.168.50.11`), faça backup com data:

   ```bash
   sudo cp /etc/turtlebot4/cyclonedds_rpi.xml \
     /etc/turtlebot4/cyclonedds_rpi.xml.bak-$(date +%Y%m%d)
   cat /etc/turtlebot4/cyclonedds_rpi.xml
   ```

3. Edite com `sudo nano /etc/turtlebot4/cyclonedds_rpi.xml`. **Não apague**
   nada (mantenha `usb0` / `wlan0` e o restante).

   **Dentro do `<General>` já existente**, acrescente (Cyclone 0.10 / Humble):

   ```xml
   <MaxMessageSize>1400B</MaxMessageSize>
   <FragmentSize>1300B</FragmentSize>
   ```

   **Dentro de `<Discovery>`** (crie o bloco se não existir; troque `PC_IP`
   pelo IP do PC, ex. `192.168.50.103`):

   ```xml
   <Discovery>
     <Peers>
       <Peer address="PC_IP"/>
     </Peers>
     <ParticipantIndex>auto</ParticipantIndex>
     <MaxAutoParticipantIndex>100</MaxAutoParticipantIndex>
   </Discovery>
   ```

   Se `<Discovery>` já existir, acrescente só o que faltar — em geral cada
   `<Peer address="..."/>` (um Peer por PC) e, se ausentes,
   `ParticipantIndex` / `MaxAutoParticipantIndex`.

4. Valide e reinicie:

   ```bash
   xmllint --noout /etc/turtlebot4/cyclonedds_rpi.xml   # se xmllint existir
   sudo systemctl restart turtlebot4
   ros2 daemon stop
   ros2 topic list --no-daemon     # /tb1/... devem continuar aparecendo
   ```

5. No PC:

   ```bash
   make robot-check-humble ROBOT_NAMESPACE=tb1 ROBOT_IP=192.168.50.11 PC_IP=192.168.50.103
   # ou só o diagnóstico DDS:
   make robot-dds-diag-humble ROBOT_NAMESPACE=tb1 ROBOT_IP=192.168.50.11 PC_IP=192.168.50.103
   ```

### Rollback

```bash
sudo cp /etc/turtlebot4/cyclonedds_rpi.xml.bak-YYYYMMDD \
  /etc/turtlebot4/cyclonedds_rpi.xml
sudo systemctl restart turtlebot4
```

(Substitua `YYYYMMDD` pela data do backup.)

## Troubleshooting (padrão tcpdump 1/12/2026)

Sintoma: ping OK, firewall off, container com `network_mode: host`, XML unicast
nos dois lados, **mas** `ros2 topic list` no PC sem `/tb1/*` e preflight
“nenhum nó descoberto”.

1. No PC (host), capture enquanto roda o diag:

   ```bash
   sudo tcpdump -ni wlp0s20f3 host 192.168.50.11 and udp
   make robot-dds-diag-humble ROBOT_IP=192.168.50.11 PC_IP=192.168.50.103
   # com log Cyclone (lê /tmp/fleet_dds/cdds.log no host depois):
   make robot-dds-diag-humble ROBOT_IP=192.168.50.11 PC_IP=192.168.50.103 ROBOT_DDS_TRACE=1
   ```

2. Padrão observado no lab:
   - robô → PC: UDP 7410/7411 (descoberta)
   - PC → robô: UDP 7410..7432 (pares pares = ParticipantIndex)
   - datagramas UDP grandes (~8 KiB) com **fragmentação IP** no Wi-Fi

3. Mitigação no **PC** (automática no XML gerado):
   - `DontRoute true` (manual TB4 — locators usb0 `192.168.186.x`; opt-out
     `ROBOT_DDS_DONTROUTE=false`)
   - `MaxMessageSize 1400B` / `FragmentSize 1300B` (opt-out
     `ROBOT_DDS_SMALL_MSG=false`)
   - `PC_IP` na interface Wi-Fi correta (não use o IP de outra NIC)

4. Mitigação no **robô** (manual, **com backup**; **não remova `usb0`**):

   Dentro de `<General>`:

   ```xml
   <MaxMessageSize>1400B</MaxMessageSize>
   <FragmentSize>1300B</FragmentSize>
   ```

   Dentro de `<Discovery>`:

   ```xml
   <Peers>
     <Peer address="PC_IP"/>
   </Peers>
   <ParticipantIndex>auto</ParticipantIndex>
   <MaxAutoParticipantIndex>100</MaxAutoParticipantIndex>
   ```

5. Interpretar `nstat` (o `make robot-dds-diag-humble` imprime antes/depois):
   - `IpReasmFails` **crescendo** durante o `ros2 topic list` → fragmentação IP
     confirmada (perda de fragmentos sobre Wi-Fi)
   - `IpReasmReqds` / `IpReasmOKs` altos também apontam reassembly
   - se `nstat` não existir no host, o target só avisa e segue

6. Trace Cyclone (`ROBOT_DDS_TRACE=1`):
   - XML com `<Tracing><Verbosity>fine</Verbosity><OutputFile>/tmp/fleet_dds/cdds.log</OutputFile>`
   - caminho no host: **`/tmp/fleet_dds/cdds.log`** (volume `/tmp/fleet_dds` em `docker-compose.robot.yml`)
   - `tail -f /tmp/fleet_dds/cdds.log` enquanto roda o diag / preflight

7. Opcional `ddsperf` ping/pong (se instalado nos dois lados):
   - no robô: `ddsperf pong`
   - no PC (mesmo `CYCLONEDDS_URI`): `ddsperf ping`
   - falha de ping com unicast+DontRoute ok no XML reforça problema de rede/MTU

8. Comandos úteis no PC:

   ```bash
   make robot-dds-diag-humble ROBOT_NAMESPACE=tb1 ROBOT_IP=192.168.50.11 PC_IP=192.168.50.103
   make robot-check-humble ROBOT_NAMESPACE=tb1 ROBOT_IP=192.168.50.11 PC_IP=192.168.50.103
   ```

## Cuidados

- **Mantenha `usb0` e `wlan0`** no XML do robô — a base Create3 usa `usb0`.
- **Um `<Peer>` por PC**; se o IP do PC mudar (DHCP), atualize ou acrescente.
- Robô **compartilhado**: reverta o XML após a sessão (rollback acima).
- Unicast só no PC **não** basta neste lab — o robô também precisa do Peer.
- Simulação Jazzy no PC **não** usa este fluxo; continue com `make docker-up`
  / `make cbsoft-up` sem `ROBOT_IP`.

## Comandos rápidos (lab)

```bash
git fetch origin && git checkout <branch-ou-main>
make robot-build-humble
make robot-dds-diag-humble ROBOT_NAMESPACE=tb1 ROBOT_IP=192.168.50.11 PC_IP=192.168.50.103
make robot-dds-diag-humble ROBOT_NAMESPACE=tb1 ROBOT_IP=192.168.50.11 PC_IP=192.168.50.103 ROBOT_DDS_TRACE=1
make robot-check-humble ROBOT_NAMESPACE=tb1 ROBOT_IP=192.168.50.11 PC_IP=192.168.50.103
make robot-up-humble ROBOT_NAMESPACE=tb1 ROBOT_IP=192.168.50.11 PC_IP=192.168.50.103
```
