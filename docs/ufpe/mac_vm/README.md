# Fleet UI no macOS (Apple Silicon) contra o TurtleBot4 real

No macOS, o **Docker Desktop** roda os contêineres atrás de uma NAT interna (`192.168.65.x`), então `network_mode: host` **não expõe** a interface Wi-Fi real (`192.168.50.x`) para o CycloneDDS — o TurtleBot4 nunca consegue devolver pacotes UDP para o Mac.

Esta pasta configura uma **VM Ubuntu 22.04 ARM64 no Lima** (`fleet-cin`) com **Docker rootful** e rede **Bridged na interface Wi-Fi `en0`** via `socket_vmnet`, encaminhando `http://localhost:5173` direto para o navegador do Mac.

## 1. Instalação (1 vez, em casa com internet)

1. Instale o `socket_vmnet` e o `lima`:
   ```bash
   brew install socket_vmnet
   brew install lima   # se o macOS for antigo e tentar compilar Go, baixe o binário oficial Darwin-arm64 em https://github.com/lima-vm/lima/releases e extraia em ~/.local
   ```

2. Configure o `socket_vmnet`, `/private/etc/sudoers.d/lima` e `~/.lima/fleet-cin.yaml`:
   ```bash
   sudo bash docs/ufpe/mac_vm/setup_socket_vmnet.sh
   ```
   *(Para usar cabo Ethernet em vez de Wi-Fi, passe `LIMA_BRIDGED_IFACE=enX`.)*

3. Crie a VM e faça o build da imagem Humble (~4 min em Apple Silicon):
   ```bash
   limactl start --name=fleet-cin --tty=false ~/.lima/fleet-cin.yaml
   limactl shell fleet-cin
   cd ~/fleet-ui-ufpe   # ou o caminho onde clonou este repositório
   make robot-build-humble
   ```

## 2. No dia do teste no CIn (Wi-Fi `TurtleLab`)

1. **Conecte o Mac na Wi-Fi `TurtleLab` primeiro** e reinicie a VM no seu Terminal normal (para a `lima0` pegar um IP `192.168.50.xxx` novo da `TurtleLab`):
   ```bash
   limactl stop fleet-cin; limactl start fleet-cin
   limactl shell fleet-cin
   ```
   > **Atenção:** rode `limactl start fleet-cin` num Terminal normal (ou com `setsid`). Se um subshell temporário fechar logo após o `start`, o `SIGHUP` derruba o `socket_vmnet` e corta a interface `lima0`.

2. **Dentro da VM**, anote o IP da `lima0` e sincronize o relógio do robô:
   ```bash
   ip -4 addr show dev lima0             # anote este IP (ex.: 192.168.50.xxx) → é o PC_IP da VM
   ping -c 3 192.168.50.11
   ssh ubuntu@192.168.50.11 "sudo date -s '@$(date +%s.%N)'"
   ```

3. **No robô (`192.168.50.11`, com backup antes)** — veja o passo a passo completo em [`../robo_real_unicast.md`](../robo_real_unicast.md):
   - Em `<General>` do `/etc/turtlebot4/cyclonedds_rpi.xml`: `<MaxMessageSize>1400B</MaxMessageSize>` e `<FragmentSize>1300B</FragmentSize>`
   - Em `<Discovery><Peers>`: `<Peer address="IP_DA_LIMA0"/>` (não apague `usb0` nem `wlan0`)
   - Reinicie o serviço: `sudo systemctl restart turtlebot4`

4. **Validar DDS e subir o Fleet UI (dentro da VM):**
   ```bash
   cd ~/fleet-ui-ufpe
   make cin-diag      # diagnóstico DDS (use ROBOT_DDS_TRACE=1 para gravar /tmp/fleet_dds/cdds.log)
   make cin-check     # checagem pré-voo (só leitura)
   make cin-up        # abra http://localhost:5173 no Chrome/Safari do Mac
   ```
   *(Plano B pelo terminal: `make cin-up-terminal`.)*

## 3. Desligar a VM quando terminar

```bash
limactl stop fleet-cin   # libera os 6 GB de RAM; o build fica salvo para a próxima vez (~15 s para religar)
```
