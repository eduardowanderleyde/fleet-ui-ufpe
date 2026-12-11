# Memória operacional · `fleet-ui-ufpe` (Experimento 1)

Registro consolidado de decisões, entregas e estado atual do projeto para passagem entre sessões e agentes.

## Mapa dos repositórios

- `fleet-ui` (`~/fleet-ui` + worktree `~/fleet-ui-dissertacao`): apenas referência/estudo e LaTeX da dissertação.
- `fleet-ui-ufpe` (`~/fleet-ui-ufpe`): **Experimento 1** — repositório ativo com Bia e Fernanda no TurtleBot4 real do CIn (`192.168.50.11`, Wi-Fi `TurtleLab` sem internet, ROS 2 Humble, domínio `0`, namespace `/tb1`).
- `fleet-ui-ufpe-2` (`~/fleet-ui-ufpe-2`): **Experimento 2** — clonado em 10/12/2026; atualmente só contém o kit `.claude/` do ECC (`713b4e1`), ainda sem código do Fleet UI. Decisão: usar `fleet-ui-ufpe` no encontro do CIn e só popular `fleet-ui-ufpe-2` depois de validar o robô real no Experimento 1 ou abrir um experimento separado.

## Linha do tempo (mais recente primeiro)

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

```bash
ping -c 3 192.168.50.11
docker stop ttb4
ssh ubuntu@192.168.50.11 "sudo date -s '@$(date +%s.%N)'"
cd ~/fleet-ui
make robot-check-humble ROBOT_NAMESPACE=tb1 ROBOT_IP=192.168.50.11
make robot-up-humble ROBOT_NAMESPACE=tb1 ROBOT_IP=192.168.50.11
```

## Regras de segurança e pendências abertas

- **Segurança:** nunca rodar `make robot-*` ou publicar `/cmd_vel` sem confirmação explícita; parada de emergência é **física** (`■ Parar` leva ~3 s / ~80 cm); simulação = domínio `42`, robô real = domínio `0`; não apagar `fleet_ws/collections/` nem `fleet_ws/agent_runs/`; não alterar `fleet_ws/scripts/cbsoft/nav_3points.py` sem autorização do Eduardo.
- **Pendências abertas:**
  - Completar a 1ª corrida real no `hall_cin_v4` com o TurtleBot4.
  - **P05:** tela de histórico de conversas consumindo `GET /api/agent/history`.
  - **P07:** criar pastas de `fleet_ws` com `HOST_IDS` (UID/GID do host) para evitar erro de permissão no `git pull`.
  - **P06:** completar problemas da 1ª semana em `docs/ufpe/REGISTRO-PROBLEMAS.md`.
  - Leitura BLE embarcada no robô (hoje feita no PC Windows + celulares com nRF Connect).
