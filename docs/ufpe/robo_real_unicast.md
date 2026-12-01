# Descoberta DDS por unicast (TurtleBot4 × Fleet-UI)

Na Wi-Fi do TurtleBot4 do CIn, a descoberta SPDP do CycloneDDS por **multicast
não chega** entre o PC e o robô — mesmo com `ros2 multicast send/receive`
funcionando nos dois sentidos e o `ufw` inativo. Com **Peers unicast nos dois
lados**, a descoberta funciona.

Diagnóstico de campo (19/11/2026): PC `192.168.50.102`, robô `192.168.50.11`.
Unicast só no PC **não** bastou; o robô também precisa do IP do PC em
`<Peers>`.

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

Referência CycloneDDS: [Discovery configuration](https://cyclonedds.io/docs/cyclonedds/latest/config/discovery-config.html)
(`Discovery/Peers`).

## Por que unicast nos dois lados?

O CycloneDDS envia anúncios SPDP para o endereço multicast e para cada
`<Peer>`. Se o multicast da descoberta DDS não atravessa a Wi-Fi do lab, cada
lado precisa listar o outro como Peer. Unicast só no PC deixa o robô sem rota
de volta para o PC na descoberta.

O robô já usa `CYCLONEDDS_URI=/etc/turtlebot4/cyclonedds_rpi.xml` (interfaces
`usb0` da base Create3 e `wlan0`). **Não apague** essas interfaces — só
acrescentar Peers.

## Lado do PC (automático)

Com `ROBOT_IP` definido e CycloneDDS (`RMW_IMPLEMENTATION=rmw_cyclonedds_cpp`),
o `docker/entrypoint.sh` gera um XML e exporta `CYCLONEDDS_URI=file://...` para
todos os processos do modo robô (`robot-check-humble`, `robot-up-humble`,
`robot-up-humble-terminal`, subprocessos do `robot_link`: mapa, AMCL, Nav2,
orquestrador, rosbag).

XML equivalente ao que funcionou em campo:

```xml
<CycloneDDS><Domain>
  <General><Interfaces><NetworkInterface address="192.168.50.102"/></Interfaces></General>
  <Discovery>
    <Peers><Peer address="192.168.50.11"/></Peers>
    <ParticipantIndex>auto</ParticipantIndex>
    <MaxAutoParticipantIndex>100</MaxAutoParticipantIndex>
  </Discovery>
</Domain></CycloneDDS>
```

O multicast **permanece ligado** por padrão (não setamos `AllowMulticast false`).

### Variáveis de ambiente

| Variável | Efeito |
|----------|--------|
| `ROBOT_IP` | Peer principal; dispara a geração do XML |
| `PC_IP` | Força o endereço da `NetworkInterface` (senão: `ip route get $ROBOT_IP` → `src`) |
| `ROBOT_PEERS` | Peers extras, separados por vírgula |
| `ROBOT_UNICAST` | `false` desliga a geração (volta ao multicast puro) |
| `ROBOT_DDS_UNICAST` | Alias legado de `ROBOT_UNICAST` |
| `ROBOT_DISABLE_MULTICAST` | `true` → opt-in: `AllowMulticast false` |
| `CYCLONEDDS_URI` | Se já estiver definido à mão, o entrypoint **não** sobrescreve |

Gerar/inspecionar o XML à mão:

```bash
python3 fleet_ws/scripts/cyclone_unicast.py 192.168.50.11 --print
python3 fleet_ws/scripts/cyclone_unicast.py 192.168.50.11 --pc-ip 192.168.50.102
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
   nada (mantenha `usb0` / `wlan0` e o restante). Dentro de `<Domain>`:

   - Se **não** existir `<Discovery>`, acrescente o bloco completo
     (troque `PC_IP` pelo IP do PC, ex. `192.168.50.102`):

     ```xml
     <Discovery>
       <Peers>
         <Peer address="PC_IP"/>
       </Peers>
       <ParticipantIndex>auto</ParticipantIndex>
       <MaxAutoParticipantIndex>100</MaxAutoParticipantIndex>
     </Discovery>
     ```

   - Se **já** existir `<Discovery>`, acrescente só o que faltar — em geral
     apenas `<Peers>` / cada `<Peer address="..."/>` (um Peer por PC).

4. Valide e reinicie:

   ```bash
   xmllint --noout /etc/turtlebot4/cyclonedds_rpi.xml   # se xmllint existir
   sudo systemctl restart turtlebot4
   ros2 daemon stop
   ros2 topic list --no-daemon     # /tb1/... devem continuar aparecendo
   ```

5. No PC:

   ```bash
   make robot-check-humble ROBOT_NAMESPACE=tb1 ROBOT_IP=192.168.50.11
   ```

### Rollback

```bash
sudo cp /etc/turtlebot4/cyclonedds_rpi.xml.bak-YYYYMMDD \
  /etc/turtlebot4/cyclonedds_rpi.xml
sudo systemctl restart turtlebot4
```

(Substitua `YYYYMMDD` pela data do backup.)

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
make robot-check-humble ROBOT_NAMESPACE=tb1 ROBOT_IP=192.168.50.11
make robot-up-humble ROBOT_NAMESPACE=tb1 ROBOT_IP=192.168.50.11
```
