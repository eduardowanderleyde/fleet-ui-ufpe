# Memória operacional · `fleet-ui-ufpe` (Experimento 1)

Registro consolidado de decisões, entregas e estado atual do projeto para passagem entre sessões e agentes.

## Mapa dos repositórios

- `fleet-ui` (`~/fleet-ui` + worktree `~/fleet-ui-dissertacao`): apenas referência/estudo e LaTeX da dissertação.
- `fleet-ui-ufpe` (`~/fleet-ui-ufpe`): **Experimento 1** — repositório ativo com Bia e Fernanda no TurtleBot4 real do CIn (`192.168.50.11`, Wi-Fi `TurtleLab` sem internet, ROS 2 Humble, domínio `0`, namespace `/tb1`).
- `fleet-ui-ufpe-2` (`~/fleet-ui-ufpe-2`): **Experimento 2** — branch `fix/revisao-kit-claude` (`d0ce920`, enviada ao GitHub em 15/12/2026): kit `.claude/` revisado (sem gatilhos automáticos `PROACTIVELY`/`MUST BE USED`, links quebrados removidos, `install.sh --dry-run`) + cópia do setup da VM Mac em `mac_vm/`. Ainda sem código do Fleet UI; decisão mantida de usar `fleet-ui-ufpe` no CIn.

## Linha do tempo (mais recente primeiro)

### 2026-12-15 — Revisão pré-campo para teste de sexta 18/12 (`fix/revisao-teste-sexta`)

- **Bugs críticos encontrados e corrigidos (funcionam com `git pull`, sem rebuild no CIn):**
  - **`backend/agents/{router,fuut_verify,noise_classifier}.py` (`typesafe_sdk`):** `Dockerfile.humble` não instalava `typesafe-sdk`, então o backend falharia no import ao subir `fleet-ui:humble`. Imports tornados opcionais/lazy (e `typesafe-sdk`, `brotli==1.2.0`, `iproute2`, `ros-humble-rosbag2-storage-mcap` adicionados ao `Dockerfile.humble`).
  - **`docker-compose.robot.yml`:** passou a montar `./backend:/workspace/backend:ro`, garantindo que `git pull` atualize `robot_link.py`, `router.py` e `run.sh` sem precisar rebuildar a imagem Humble no lab.
  - **`fleet_ws/scripts/cbsoft/bag_to_nav_csv.py` (`make cbsoft-csv`):** lia só `storage_id="mcap"`, mas no Humble o collector grava `sqlite3`. Agora lê `metadata.yaml` e tenta `mcap`/`sqlite3`.
  - **`Makefile` (`robot-dds-diag-humble`):** `ip -4 addr` e `ip route get` ficaram opcionais (`|| true`), sem abortar antes do `ros2 topic list` se `iproute2` faltar na imagem antiga.
  - **`Makefile` (`robot-up-humble*`, P07):** ordem `$(ROBOT_ENV) ROS_DISTRO=humble` corrigida e pastas montadas (`routes`, `collections`, `agent_runs`, `runs_history`, `/tmp/fleet_dds`) criadas antes com o usuário do host.
  - **`fleet_ws/scripts/robot_preflight.py`:** `evaluate_rate` agora valida `MIN_RATE_HZ` também em `/tb1/scan` e `/tb1/odom`; aviso de incompatibilidade Jazzy↔Humble só aparece fora do Humble.
  - **`backend/run.sh`:** faz `source "/opt/ros/${ROS_DISTRO:-jazzy}/setup.bash"` em vez de fixar `jazzy`.
- **Simplificação para campo:** novos atalhos no `Makefile` já preenchidos com `ROBOT_NAMESPACE=tb1 ROBOT_IP=192.168.50.11`: `make cin-diag`, `make cin-check`, `make cin-up`, `make cin-up-terminal` (aceitam `PC_IP=...` e `ROBOT_DDS_TRACE=1`).
- **Setup validado no macOS (Apple Silicon — VM `fleet-cin`):**
  - Adicionados template Lima (`fleet-cin.yaml.tmpl`), script `setup_socket_vmnet.sh` e guia em `docs/ufpe/mac_vm/` (e espelhado em `fleet-ui-ufpe-2/mac_vm/`).
  - VM `fleet-cin` criada no Mac (`MacEduardo-161`, Ubuntu 22.04 ARM64, `vz`, 4 CPUs, 6 GB RAM, 24 GB disco, Docker rootful + Bridged Wi-Fi `en0` → `lima0` via `/opt/socket_vmnet/bin/socket_vmnet` + `/private/etc/sudoers.d/lima`), imagem `fleet-ui:humble` buildada em 3m42s e symlink `~/fleet-ui-ufpe` criado.
  - **Cuidado operacional descoberto em campo:** sempre rodar `limactl start fleet-cin` num Terminal interativo normal (ou `setsid`); fechar subshell temporário envia `SIGHUP` ao `socket_vmnet` e derruba `lima0`. Também rodar o sync de relógio (`date +%s.%N`) **dentro da VM Ubuntu**, pois o `date` BSD do macOS não tem `%N`.
  - **Testes validados ponta a ponta na `fleet-cin`:** 222 testes Python/ROS 2 Humble OK dentro do `fleet-ui:humble`; 12/12 Vitest OK (Node 22); `make cin-diag ROBOT_DDS_TRACE=1` OK; `fake_turtlebot4` ↔ `robot-check-humble` **14/14 `[OK]`**; `POST /api/robot/connect` → mapa `hall_cin_v4` + AMCL + Nav2 Humble ativos + `fleet_orchestrator ready` + `robot_wiggle` em 22 s; acesso direto do Mac em `http://localhost:5173`.
- **Ajustes de interface (`c74f304`):**
  - Removido *Rótulo da execução — opcional* de `ConfigForm.jsx`.
  - `⏺ Gravar` | `▶ Reproduzir` em controle segmentado de 1 linha; `Robô` compacto; pontos `1 → 2 → 3` em card recuado; tópicos de `Gravar bag` em chips compactos; `Missão Coordenada` recolhe para 1 linha (`externa ▾`) quando já há simulação externa; botões `▶ Executar replay` / `■ Parar` fixos no rodapé da coluna esquerda (`App.jsx`).
  - `docker-compose.robot.yml` agora monta `./frontend/src:/workspace/frontend/src:ro` (atualizações visuais entram sem rebuild).
- **Simulação sob demanda na VPS HostGator (`fleet-vps` / `108.174.149.90`, 4 vCPUs, 7,8 GB RAM, 136 GB livres):**
  - **Regra:** VPS serve **apenas para simulação** (`cbsoft-up`) — nunca para o robô real (a Wi-Fi `TurtleLab` não tem internet e Nav2 exige rede local).
  - Clonada em `/home/eduardo/apps/fleet-ui-ufpe` (`fix/revisao-teste-sexta`), imagem `fleet-ui:dev` (Jazzy) buildada em 8m07s, com `docker-compose.vps.yml` travando `5173`/`8000` em **`127.0.0.1`** (zero exposição pública) e limitando RAM/CPU (`sim` 2,6 GB / 2 CPUs; demais 512 MB / 0,5 CPU) para proteger os 23 containers de produção (Supabase, n8n, bacurau, etc.).
  - **Corrida completa validada na VPS (`job #c5f3319f`):** `96,171 m` a `0,249 m/s` (`386,6 s`), `228,4` pts LiDAR/scan; CSV convertido com sucesso (`fleet_ws/collections/cbsoft/navegacao_2_trechos_2026-12-15_21-40-02.csv`, 1.910 linhas, 2/2 alvos `SUCCEEDED`). Containers desligados ao final (4,8 GB RAM livres na VPS).

### 2026-12-10 — Preparação para o robô real no CIn (`main` em `e1af610`)

- **Foco:** a simulação e a análise de RSSI já estão validadas (Tabela 3 de 19/05 recalculada com diferenças < 0,4 dBm e < 0,3 m). A partir de agora o uso no CIn é praticamente **sempre o robô real**.
- **Último commit na `main` antes de hoje:** `adfb0a2` (01/12/2026, merge do PR #3 — unicast automático do CycloneDDS no PC com `PC_IP`, `ROBOT_PEERS` e `docs/ufpe/robo_real_unicast.md`). Em branch aberta: `dac2a2e` (07/12/2026, PR #4).
- **PRs mergeados na `main` hoje (todos com 5/5 checks de CI verdes):**
  - **PR #6 (`b50e7a0`, T1):** atualizou `docs/ufpe/manual.html`, regerou e validou visualmente `docs/ufpe/Manual_FleetUI_teste_BLE.pdf` e atualizou `README.md` para os alvos `*-humble`, `ROBOT_NAMESPACE=tb1` e passo de `<Peers>` no robô (`docs/ufpe/robo_real_unicast.md`).
  - **PR #8 (`3f8700b`, T2):** criou `AGENTS.md` enxuto na raiz com comandos certos, regras de segurança, rotina do registro e respostas rápidas para Bia e Fernanda.
  - **PR #4 (`f69c415`):** trouxe `DontRoute true` (manual oficial TB4/Create3), `MaxMessageSize 1400B` / `FragmentSize 1300B` (mitigação de fragmentação IP no Wi-Fi vista no `tcpdump` de 01/12), `ROBOT_DDS_DISCOVERY_SEC=12` e `make robot-dds-diag-humble`.
    - **Bug encontrado e corrigido na revisão (`917d685`):** o PR #4 assumia que `network_mode: host` compartilhava `/tmp/cdds.log` com o host (falso em Docker; `network_mode: host` só compartilha rede, não `/tmp`). Corrigido montando o volume `/tmp/fleet_dds:/tmp/fleet_dds` em `docker-compose.robot.yml` e gravando o trace em `/tmp/fleet_dds/cdds.log`.
    - Opt-outs em campo sem rebuild: `ROBOT_DDS_SMALL_MSG=false` e `ROBOT_DDS_DONTROUTE=false`.
  - **PR #7 (`e1af610`, P09):** `make robot-check`, `make robot-up` e `make robot-up-terminal` (alvos antigos em Jazzy) agora falham rápido com código 2 e mensagem clara apontando os equivalentes `*-humble` com `ROBOT_NAMESPACE=tb1 ROBOT_IP=192.168.50.11` (escape: `ALLOW_JAZZY_ROBOT=1`), coberto por `tests/test_makefile_robot_targets.py`.
- **PRs deixados abertos (sem misturar com a `main`):**
  - PR #5 (`claude/kit-agentes`): pasta `.claude/` com agentes/skills/comandos do Claude Code.
  - PR #1 (`cursor/experimento-h2-real-serie-controlada-4b4a`): protocolo H2-real (série controlada curta).

## Comandos com o robô ligado no CIn (`192.168.50.11`)

### No Mac (VM `fleet-cin`, conectado primeiro na Wi-Fi `TurtleLab`)
```bash
limactl stop fleet-cin; limactl start fleet-cin
limactl shell fleet-cin
ip -4 addr show dev lima0               # anote o IP 192.168.50.xxx → pôr em <Peers> no robô
ping -c 3 192.168.50.11
ssh ubuntu@192.168.50.11 "sudo date -s '@$(date +%s.%N)'"
cd ~/fleet-ui-ufpe
make cin-diag                           # ou: make cin-diag ROBOT_DDS_TRACE=1
make cin-check                          # checagem pré-voo (só leitura)
make cin-up                             # abrir http://localhost:5173 no navegador do Mac
```

### No PC Ubuntu do CIn (`pc044`)
```bash
ping -c 3 192.168.50.11
docker stop ttb4
ssh ubuntu@192.168.50.11 "sudo date -s '@$(date +%s.%N)'"
cd ~/fleet-ui
make cin-diag     # ou: make cin-diag PC_IP=192.168.50.xxx
make cin-check    # checagem pré-voo (só leitura)
make cin-up       # sobe Fleet UI contra o /tb1 (plano B: make cin-up-terminal)
```

## Simulação sob demanda na VPS (`fleet-vps` · `108.174.149.90`)

```bash
# Ligar simulação na VPS (~35 s, imagem já buildada):
ssh -o ClearAllForwardings=yes fleet-vps "cd /home/eduardo/apps/fleet-ui-ufpe && ROS_DOMAIN_ID=42 WORLD=cbsoft_open LOCALIZATION=amcl HEADLESS=True NAV2_DEFAULT_SERVER_TIMEOUT_MS=1000 NAV2_NAVFN_USE_ASTAR=true X_POSE=1.0216323137283325 Y_POSE=16.61626625061035 YAW=0.0 docker compose -f docker-compose.yml -f docker-compose.vps.yml up -d"

# Abrir túnel no Mac e acessar http://localhost:5174:
ssh -F /dev/null -i ~/.ssh/hostgator_ai -p 22022 -L 5174:127.0.0.1:5173 -N eduardo@108.174.149.90

# Desligar simulação na VPS ao terminar:
ssh -o ClearAllForwardings=yes fleet-vps "cd /home/eduardo/apps/fleet-ui-ufpe && docker compose -f docker-compose.yml -f docker-compose.vps.yml down"
```

## Regras de segurança e pendências abertas

- **Segurança:** nunca rodar `make robot-*` ou publicar `/cmd_vel` sem confirmação explícita; parada de emergência é **física** (`■ Parar` leva ~3 s / ~80 cm); simulação = domínio `42`, robô real = domínio `0`; não apagar `fleet_ws/collections/` nem `fleet_ws/agent_runs/`; não alterar `fleet_ws/scripts/cbsoft/nav_3points.py` sem autorização do Eduardo.
- **Pendências abertas:**
  - Completar a 1ª corrida real no `hall_cin_v4` com o TurtleBot4.
  - **P05:** tela de histórico de conversas consumindo `GET /api/agent/history`.
  - **P07:** corrigido no `Makefile` (15/12, cria pastas com usuário do host antes do `docker compose up`).
  - **P06:** completar problemas da 1ª semana em `docs/ufpe/REGISTRO-PROBLEMAS.md`.
  - Leitura BLE embarcada no robô (hoje feita no PC Windows + celulares com nRF Connect).

## Rumo do projeto pós-defesa (decidido com o Eduardo em 16/12/2026)

Posicionamento: **não competir como gerenciador de frota** (Open-RMF/rmf-web, free_fleet e InOrbit já ocupam esse espaço). O diferencial do Fleet UI é ser **a ferramenta de referência para coleta automática e reproduzível de RSSI BLE com robô**. Os trabalhos parecidos (Sensors 2021, UW/TurtleBot3, arXiv com TurtleBot4+AMCL) dirigem o robô no joystick e sofrem com sincronização, velocidade e atraso do scan.

Ordem combinada:
1. **Até a defesa:** só o teste real de 18/12 → dados → dissertação. Nada de feature nova.
2. **BLE embarcado no robô** (ESP32 ou o Raspberry do TB4) gravando RSSI e pose no mesmo relógio, no lugar do PC Windows + nRF Connect. É a prioridade técnica após a defesa.
3. **Dataset público** (pose + RSSI + mapa `hall_cin_v4` + protocolo) para outros citarem.
4. **Amostragem ativa:** o robô escolhe onde medir pela incerteza do mapa de sinal (uso natural dos agentes). Entra como "trabalhos futuros" na dissertação; candidato a artigo ou doutorado.
- Carreira: os itens 2 e 3 + CI rodando a simulação a cada commit tornam o Fleet UI o projeto principal do portfólio de **DevOps/Deployment Engineer de robótica** (ROS 2 + Docker + CI/CD).
