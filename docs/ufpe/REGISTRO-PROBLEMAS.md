# Registro de problemas: testes no CIn com Bia e Fernanda

Aqui entra **todo problema** que aparecer nos testes. Ele vai para a dissertação.
Marque sempre de onde o problema veio:

- **FLEET UI**: falha do software (bug, travou, perdeu dado, tela confusa, comando do roteiro errado).
- **PROJETO**: falha no projeto ou ambiente do teste BLE (robô, rede, celulares, script do Windows, configuração do TurtleBot4).

Regra: anote na hora, mesmo que pareça pequeno. Depois a gente classifica.

---

## Antes de cada sessão

- [ ] `git pull` e anotar o commit: `git log -1 --oneline`
- [ ] Usar os comandos **Humble**, sempre com `ROBOT_IP` (`make robot-build-humble`, `make robot-check-humble ROBOT_NAMESPACE=tb1 ROBOT_IP=...`, `make robot-up-humble ROBOT_NAMESPACE=tb1 ROBOT_IP=...`). O `Roteiro_teste_CIn.pdf` da 1ª semana ainda mostra `make robot-check` e `make robot-up`, que não funcionam com o robô (ver P01).
- [ ] Conferir que o IP deste PC está em `<Peers>` no `/etc/turtlebot4/cyclonedds_rpi.xml` do robô (ver P10)
- [ ] Anotar: data, quem testou, PC/sistema
- [ ] Gravar a tela (OBS ou gravador do sistema). Se tudo falhar, é o backup

## Depois de cada sessão

- [ ] Antes do `make docker-down`, conferir se `fleet_ws/agent_runs/` tem arquivos (conversas com os agentes)
- [ ] Copiar `fleet_ws/collections/` **e** `fleet_ws/agent_runs/` para pendrive ou nuvem
- [ ] Preencher a sessão abaixo

---

## Problemas conhecidos

| # | Data | Tipo | O que aconteceu | Impacto | Status |
|---|------|------|-----------------|---------|--------|
| P01 | 10/11/2026 | FLEET UI | O container Jazzy do PC não descobria o robô Humble via DDS. `ros2 topic list` mostrava só `/parameter_events` e `/rosout`, embora o multicast funcionasse. | Teste com o robô real não andou | Contornado: imagem `fleet-ui:humble` e alvos `*-humble` (commit 486bfdd). Detalhes em `robo_real.md`, seção "Caderno de Campo". Em 19/11 o mesmo sintoma voltou com Humble (P10): a causa pode ter sido a descoberta por multicast, não a versão |
| P02 | 10/11/2026 | PROJETO | O TurtleBot4 do CIn publica com namespace `/tb1/` (`/tb1/scan`, `/tb1/odom`), e o Fleet UI esperava tópicos sem prefixo. | Checagem pré-voo e Nav2 sem dados | Corrigido: `ROBOT_NAMESPACE=tb1` (commit a2d5643) |
| P03 | semana de 09/11/2026 | FLEET UI | O roteiro em PDF entregue às testadoras ficou desatualizado depois de P01/P02: os comandos e o passo do Nav2 Humble mudaram. | Risco de seguir o caminho antigo | Corrigido em 16/11/2026: roteiro novo na main (0ef640a) |
| P04 | semana de 09/11/2026 | FLEET UI | As conversas com os agentes sumiram quando o PC/aplicação fechou. Causas: `agent_runs` não era volume no Docker (`docker compose down` apagava) e a conversa só era gravada ao terminar. | Perda de dados do teste | Corrigido na main em 15/11/2026 (c5ba7ce) |
| P05 | semana de 09/11/2026 | FLEET UI | A tela não mostra conversas antigas. O backend tem `/api/agent/history`, mas nenhuma tela usa. Fechou a aba, a conversa some da tela. | Usuária acha que perdeu tudo | Aberto |
| P06 | | | *(completar com os outros problemas da 1ª semana)* | | |
| P07 | 19/11/2026 | FLEET UI | `git pull` falhou por permissão em `fleet_ws`: pastas criadas pelo Docker ficam do root. Resolvido com `chown`. | Atraso no começo da sessão | Corrigido em 15/12/2026 (`ENSURE_FLEET_DIRS` no `Makefile` cria as pastas com o usuário do host antes do `docker compose up`) |
| P08 | 19/11/2026 | PROJETO | Disco cheio no PC do lab durante o `make robot-build-humble`. As duas imagens somam ~12 GB (dev 7,7 GB, humble 4,4 GB). Liberado com `docker builder prune`. | Build parou | Contornado na hora |
| P09 | 19/11/2026 | FLEET UI | `make robot-up` (alvo antigo, Jazzy) falhou com `/opt/ros/humble/setup.bash: No such file`. Com os alvos `*-humble` passou. | Confusão entre alvos antigos e novos | Corrigido em 10/12/2026 (PR #7, `e1af610`): alvos antigos falham com aviso apontando `*-humble` (escape `ALLOW_JAZZY_ROBOT=1`) |
| P10 | 19/11/2026 | PROJETO + FLEET UI | Com Humble, a checagem continuou sem achar nenhum nó do robô (10 FALHAs). Ping e `ros2 multicast` OK nos dois sentidos, robô publicando todos os `/tb1/...`, `ufw` inativo. A descoberta do DDS por multicast não chega do robô ao PC nessa rede; com unicast nos dois lados (cada um com o outro como peer) o PC recebeu as mensagens. PROJETO: rede/config DDS do robô. FLEET UI: não tinha unicast automático (a doc dizia que o Makefile gerava o XML, mas não gerava). | Teste com o robô real não andou de novo | PC: corrigido na branch `fix/dds-unicast-robo` (XML gerado a partir do `ROBOT_IP`). Robô: falta pôr o IP do PC em `<Peers>`, com backup (`robo_real.md`) |
| P11 | 19/11/2026 | PROJETO | Relógio do robô atrasado; acertado via SSH. | Checagem de relógio falharia | Contornado na hora |
| P12 | 18/12/2026 | PROJETO + FLEET UI | Com `AllowMulticast` padrão (`true`), RPi enviava `/tb1/scan` por multicast `239.255.0.1` e o AP TP-Link descartava (0 Hz na VM); com `AllowMulticast=false`, `/tb1/scan` chegava a 6,5 Hz mas a base Create 3 (`192.168.50.100`, porta efêmera `47030`) só é descoberta via SPDP multicast e `/tb1/odom` sumia. | Pré-voo não recebia `/tb1/scan` e `/tb1/odom` simultâneos | Corrigido em 18/12/2026: `<AllowMulticast>spdp</AllowMulticast>` (descoberta SPDP multicast + dados 100% unicast) validado em campo (6,8 Hz scan + 19,6 Hz odom juntos) e integrado em `cyclone_unicast.py` + `Makefile` (`cin-*`) |
| P13 | 18/12/2026 | FLEET UI | `sensor_collector` morria no `enable_collection` em ROS 2 Humble com `TypeError`: `TopicMetadata` no Jazzy aceita 5 args `(id, name, type, "cdr", [])`, mas no Humble aceita 4 `(name, type, "cdr", "")`. | Replay com gravação de bag falhava com timeout | Corrigido em campo em 18/12/2026 (`7bed732`): fallback `try/except TypeError` em `fleet_data_collector/main.py` |
| P14 | 18/12/2026 | PROJETO | Base Create 3 (`192.168.50.100` / `usb0` `192.168.186.2`) em estado `Docked` parou de anunciar `/tb1/odom`, `IMU` e `Mouse`, com relógio atrasado ~115 dias (`2026-08-25`). | Pré-voo falhava em `/tb1/odom`, TF e relógio | Contornado em campo: retirado o robô da base, sincronizado RPi sem atraso de senha (SSH `ControlMaster`) e reiniciado `chrony` (`allow 192.168.186.0/24`); Create 3 sincronizou via NTP (`Drop 0`, defasagem `+0,054 s`) |
| P15 | 18/12/2026 | FLEET UI | Ao dar zoom no mapa (`useMapCanvas.js`), `ResizeObserver` recriava-se a cada atualização de pose (~200 ms) e chamava `fitMap()`, resetando o zoom; pan exigia botão direito (difícil no trackpad do macOS). | Impossível acompanhar trajetos curtos de perto | Corrigido em campo em 18/12/2026 (`a28cfa6`): trava `userZoomedRef`, botões `🎯 Perto`/`+`/`-` e pan com clique esquerdo |

---

## Sessões de teste

### Sessão 2026-11-19: Bia

- Commit do Fleet UI: 0ef640a (main)
- PC / sistema: pc044, Ubuntu, Wi-Fi TurtleLab 192.168.50.102; robô 192.168.50.11 (Humble, Cyclone, domínio 0, `/tb1`)
- Corridas feitas / concluídas: 0 (o PC não descobriu o robô; ver P10)
- Diagnóstico feito com o agente do Fleet UI: P07, P08, P09, P10, P11
- Arquivos em `agent_runs` e `collections` copiados? onde: (preencher)

Copie este bloco para cada sessão.

### Sessão 2026-12-18: Eduardo (solo — validação técnica em hardware real)

- Commit do Fleet UI: `01bf8c8` → `7bed732` → `a28cfa6` (`fix/revisao-teste-sexta`)
- PC / sistema: MacBook Apple Silicon (`MacEduardo-161`) rodando VM Ubuntu 22.04 ARM64 (Lima `fleet-cin`, `lima0` Bridged `192.168.50.102`, imagem `fleet-ui:humble`) + internet simultânea por cabo Ethernet (`en6`) / iPhone USB (`en12`); robô `192.168.50.11` (RPi 4) + `192.168.50.100` (Create 3, `usb0` `192.168.186.2`), TP-Link `TurtleLab` montado sobre o robô.
- Resultados:
  - `make cin-diag`: `IpReasmFails: 0 → 0`, `IpFragCreates: 0 → 0` (`collections/cin_diag_20261218.txt`).
  - `make cin-check` com `<AllowMulticast>spdp</AllowMulticast>`: **14/14 `[OK]`** (22 nós, `/tb1/scan` **6,8 Hz** `+0,214 s`, `/tb1/odom` **19,6 Hz** `+0,054 s`, TF `odom → base_link` OK — `collections/cin_check_20261218.txt`).
  - Interface web (`http://localhost:5173`): **15/15 OK**, `Nav2 ON`, AMCL ativo, giro `robot_wiggle` executado fisicamente no robô.
  - Corridas gravadas em SQLite3 (`collections/default/`, 6 bags): destaque para `sala_1m_15esq_1m` (`2026-12-18_18-54-32_295577_c5376762`, 1,37 MB, 19,2 s, **2,029 m** em `/odom`, 335 `/odom`, 125 `/scan`, 9 `/amcl_pose`) sobre mapa aberto `cbsoft_open`.
- Problemas descobertos e corrigidos na sessão: P12, P13, P14, P15.
- Nota: XML do robô atualizado com `.102` e `1400B/1300B` (mantendo `.103`, backup em `/etc/turtlebot4/cyclonedds_rpi.xml.bak-20261218`).

### Sessão AAAA-MM-DD: NOMES

- Commit do Fleet UI:
- PC / sistema:
- Corridas feitas / concluídas:
- Como o robô foi posto no START (marca, direção):
- Arquivos em `agent_runs` e `collections` copiados? onde:

| Hora | Tipo (FLEET UI / PROJETO) | Passo do roteiro | O que esperava | O que aconteceu | Print/vídeo |
|------|---------------------------|------------------|----------------|-----------------|-------------|
| | | | | | |

Frases das testadoras (entre aspas):
