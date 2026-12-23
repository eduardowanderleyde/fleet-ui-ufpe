# Memória operacional · `fleet-ui-ufpe` (Experimento 1)

Registro consolidado de decisões, entregas e estado atual do projeto para passagem entre sessões e agentes.

## Mapa dos repositórios

- `fleet-ui` (`~/fleet-ui` + worktree `~/fleet-ui-dissertacao`): apenas referência/estudo e LaTeX da dissertação.
- `fleet-ui-ufpe` (`~/fleet-ui-ufpe`): **Experimento 1** — repositório ativo com Bia e Fernanda no TurtleBot4 real do CIn (`192.168.50.11`, Wi-Fi `TurtleLab` sem internet, ROS 2 Humble, domínio `0`, namespace `/tb1`).
- `fleet-ui-ufpe-2` (`~/fleet-ui-ufpe-2`): **Experimento 2** — branch `fix/revisao-kit-claude` (`d0ce920`, enviada ao GitHub em 15/12/2026): kit `.claude/` revisado (sem gatilhos automáticos `PROACTIVELY`/`MUST BE USED`, links quebrados removidos, `install.sh --dry-run`) + cópia do setup da VM Mac em `mac_vm/`. Ainda sem código do Fleet UI; decisão mantida de usar `fleet-ui-ufpe` no CIn.

## Linha do tempo (mais recente primeiro)

### 2026-12-23 — Métricas da volta corrigidas no Humble (sessão Claude na VPS)

- **Corrigido:** novo `fleet_ws/scripts/bag_storage.py` com `storage_ids()` (lê o `storage_identifier` do `metadata.yaml`) e `close_reader()` (só fecha se o leitor tiver `close()`), usado em `experiment_repeatability.py` e `analyze_runs.py`.
- **`analyze_runs.py` tinha o mesmo bug, e pior:** no Humble a leitura da trajetória parava com `AttributeError`, ou seja, a comparação entre voltas (RMSE) falharia inteira na série N≥5.
- **Testado** com um bag de simulação de 16/12 copiado e regravado em sqlite3, lido em `ros:humble-ros-base` e em Jazzy (sqlite3 e mcap): mesmas métricas nos três casos (odom 96,171 m; scan médio 228,4 pontos). Antes, no Humble: `{}`.
- **Confirmado com os 6 bags reais de 18/12** (cópias; originais em `~/apps/campo-18-12/collections`, hashes iguais antes e depois). Humble e Jazzy deram resultados idênticos. Completo em `~/apps/campo-18-12/metricas_recuperadas_2026-12-23.json`.

  | Bag (hora UTC) | Percurso `/odom` | Janela `/odom` | Em movimento | LiDAR: média / mín. de pontos válidos | Scans |
  |---|---|---|---|---|---|
  | 18:11:13 | vazio (0 mensagens) | – | – | – | 0 |
  | 18:21:00 | 0,260 m | 9,36 s | 1,2 s | 1005,4 / 979 | 55 |
  | 18:22:24 | 0,811 m | 11,96 s | 3,4 s | 992,7 / 970 | 86 |
  | 18:23:04 | 0,822 m | 11,70 s | 3,5 s | 1010,1 / 984 | 80 |
  | 18:41:40 | 1,127 m | 81,24 s | 23,6 s | 985,2 / 770 | 544 |
  | 18:54:32 (`sala_1m_15esq_1m`) | 2,029 m | 19,20 s | 9,7 s | 987,6 / 930 | 125 |

  - "Em movimento" = do primeiro ao último passo de `/odom` acima de 2 mm (inclui pausas no meio). O `odom_avg_speed_ms` do resumo usa a janela inteira, com o robô parado: na volta de 2 m dá 0,106 m/s, contra ~0,21 m/s em movimento.
  - Só há 1 volta da rota da sala: não serve para repetibilidade.
- **A testar:** a correção rodando ao vivo no TurtleBot4 (resumo ao fim da volta).
- **No PC do CIn:** basta `git pull`; `fleet_ws/scripts/` é montado do repositório, sem refazer a imagem.

### 2026-12-22/23 — Vídeos do teste de 18/12 + inventário (sessão Claude na VPS)

- **Vídeos** (gravados em 18/12, enviados pelo WhatsApp em 22/12) em `~/apps/fleet-videos/`, com folhas de quadros em `_sheets/`. 1024×576, com áudio de fundo baixo (não transcrito):
  - `14.55.19` (82 s): **demo principal**. Fleet UI "Conectado — robô real 192.168.50.11" → rota da sala (3 pontos) → Executar → robô andando.
  - `14.56.25` (50 s): `teste_1m` no `hall_cin_v4`, log "✓ Sucesso · sem falhas", `/odom 207 · /scan 80` (bate com o bag 18:23:04).
  - `14.56.31` (28 s): outra volta de 1 m, com reposicionamento à mão.
  - `14.58.17` (24 s): close do robô (roteador TurtleLab 192.168.50.1, etiqueta .11, LiDAR, display, lightring). **A partir de ~16 s aparecem humanoides do laboratório: cortar.**
- **Bug achado no vídeo 14.56.25 (corrigido em 23/12, ver acima):** `experiment_repeatability.py:468` chama `reader.close()`, e o `SequentialReader` do Humble não tem `close` → `_bag_compute_metrics` cai no `except` e o resumo da volta no robô real **perde as métricas** (distância odom, pontos do scan). O bag fica íntegro. Correção: `if hasattr(reader, "close"): reader.close()`. Junto: `_bag_sensor_summary`/`_bag_compute_metrics` tentam `mcap` antes do `sqlite3` (2 linhas de `[ERROR]` no log e rótulo "(mcap)" errado) → ler o `storage_identifier` do `metadata.yaml`.
- **Atenção na defesa:** no vídeo 14.55.19, o seletor de mapa da tela mostra "warehouse" durante a rota da sala. É só o fundo desenhado no canvas (`useMapCanvas.js`), não o mapa do `map_server` (`cbsoft_open`). Ter a resposta pronta ou cortar o trecho.
- **Opções em aberto oferecidas ao Eduardo:** (a) ~~corrigir o bug do `close()` + o rótulo mcap~~ (feito em 23/12); (b) montar um vídeo-demo de ~40 s (tela + robô + close, sem áudio, com legendas).
- **Inventário de artefatos na VPS (fora do git):**
  - `~/apps/campanha-longa/`: `run_relaunch_cbsoft.py`, `analise_longa.py` (desvio lateral + GT), `figura_longa.py`, `analise_longa.json`, `overlay_longa_gt.png`, `run.log`.
  - `~/apps/dissertacao-rascunhos/`: `dissertacao_2026-12-21.pdf` + `dissertacao_overleaf_2026-12-21.zip` (atuais); `apresentacao_fleet_ui_2026-12-21_revisada.pptx/.pdf` (atuais); `corrigir_pptx.py`; `ficha_sexta_18_12.pdf/.html`; `secao_visao_intuitiva.tex`; `previa_secao_4.1.pdf`; versões antigas de 16 e 18/12.
  - `~/apps/fleet-ui-dissertacao-vps/` (clone da branch `dissertacao-revisao-2026-12-15`, HEAD `1a463db`).
  - Dados: `fleet_ws/collections/campanha_longa_2026-12-16/` (10 replays de 96 m com GT) e `..._sem_gt/` (1ª tentativa, só odom).

### 2026-12-18 — Revisão pós-campo

- **21/12, slides:** `~/apps/dissertacao-rascunhos/apresentacao_fleet_ui_2026-12-21_revisada.pptx` (+ PDF renderizado). O `.pptx` enviado já tinha parte das correções. Aplicado: KPI da capa "~96 m em simulação"; slide 4 com 10 services e ~220 testes; slide 6 com o percurso_cbsoft "apenas selecionado, não executado no robô real"; slide 10 com FUUT temporal "0 (≤ 200 ms)"; slides 12 e 15 com a ressalva "1 execução, em /odom" e "125 quadros · 20.736 pontos"; slide 14 com P12 sem o IpReasm; slide 17 com Zenodo/Hugging Face. Pendência menor: a figura do slide 14 (`campo_ufpe_dds_diagnostico`) ainda traz "IpReasmFails 0→0" dentro da imagem, na barra spdp.
- **21/12:** dissertação em `1a463db`, que reforça "em simulação" junto dos ~96 m (Cap. 9, legendas do Cap. 8, resumo e abstract). O zip que o Eduardo enviou era idêntico a `718c08c`. Pacote novo: `~/apps/dissertacao-rascunhos/dissertacao_overleaf_2026-12-21.zip` + `dissertacao_2026-12-21.pdf`. Os slides seguem aguardando o `.pptx` na VPS.
- **DECISÃO do Eduardo (18/12, noite):** no robô REAL o experimento é a **rota curta da sala** `sala_1m_15esq_1m` (1 m + curva de 15° + 1 m, ~2 m). **Os 96 m (`percurso_cbsoft`) ficam SÓ em simulação**: não há plano de rodar 95–96 m no TurtleBot4. Dissertação ajustada em `718c08c` (os próximos passos no hardware são a série N≥5 desse percurso com fita métrica no ponto final + SUS; a subseção de ~96 m tem "Simulação" no título). O script de correção dos slides está em `~/apps/dissertacao-rascunhos/corrigir_pptx.py`, aguardando o `.pptx` ser enviado à VPS.
- **Revisão do Claude (VPS) em 18/12 à noite**, commit `f754b8f` na branch `dissertacao-revisao-2026-12-15`: ajustes de rigor na `sec:res_ufpe_hardware`.
  - Fragmentação: "compatível com a mitigação" em vez de "confirmou". A contribuição isolada dos 1400 B não foi medida, porque falta o controle com `ROBOT_DDS_SMALL_MSG=false`.
  - Causa real: o AP descartava **tráfego multicast** (inclusive tópicos pequenos como `/tb1/ip`), e não "pacotes grandes".
  - LiDAR: 20.736 pontos válidos no total, e não "1.000 por quadro".
  - Os 8,46 cm e 7,43 cm vêm de **1 execução, em `/odom`, sem referência externa**, com o mapa `cbsoft_open` diferente da sala.
  - O alcance do AP não foi medido; "comprovado" virou "demonstrado".
  - Compila limpo; os avisos de overfull são pré-existentes. Zip novo em `~/apps/dissertacao-rascunhos/dissertacao_overleaf_2026-12-18.zip` (44 arquivos) + PDF `dissertacao_2026-12-18.pdf`. **No Mac: `git pull` antes de editar e usar o zip novo (o de 18/12 do Mac é anterior a `f754b8f`).**
- Pendente: avisar Bia e Fernanda que `/etc/turtlebot4/cyclonedds_rpi.xml` ficou com `.102` + 1400B/1300B (o backup é `.bak-20261218`).

### 2026-12-18 — Teste solo no CIn-UFPE (em andamento ~15h08)

- **~14h — Conectividade MacBook + VM `fleet-cin`:** internet simultânea por cabo Ethernet do CIn (`en6`) ou USB do iPhone (`en12`) + Wi-Fi `en0` na `TurtleLab` (`192.168.50.101`). VM Lima `fleet-cin` (`lima0` Bridged) pegou **`192.168.50.102`** com **0% de perda** no ping para o RPi (`192.168.50.11`, ~7,5–10 ms) e para a base Create 3 (`192.168.50.100`, ~6–50 ms). Roteador TP-Link `TurtleLab` (`192.168.50.1`) vai montado **em cima do próprio robô** (mitiga o risco de alcance Wi-Fi nos 95 m).
- **XML do robô aplicado com backup:** salvo `/etc/turtlebot4/cyclonedds_rpi.xml.bak-20261218`; adicionados `<Peer address="192.168.50.102"/>` (mantendo `.103`, `usb0`, `wlan0`, `DontRoute`) + `<MaxMessageSize>1400B</MaxMessageSize>` + `<FragmentSize>1300B</FragmentSize>`, e `turtlebot4.service` reiniciado. **Lembrar de restaurar o `.bak-20261218` no fim da sessão!**
- **`make cin-diag` PASSOU DE PRIMEIRA (`fleet_ws/collections/cin_diag_20261218.txt`):** tópicos `/tb1/*` descobertos direto do Mac (`scan`, `cmd_vel`, `tf`, `tf_static`, `battery_state`, `imu`, `wheel_status`…) e 11 nós do RPi, com **`IpReasmFails: 0 → 0`** e **`IpFragCreates: 0 → 0`** (comprova em campo a mitigação de fragmentação IP de 01/12).
- **Achados críticos de engenharia em campo (para Seção 8.9 da dissertação):**
  1. **`AllowMulticast` precisa ser `spdp` (nem `true` nem `false`!):**
     - Com `AllowMulticast` padrão (`true`): descoberta SPDP/SEDP funcionava, mas o RPi mandava `/tb1/scan` (6,7 Hz localmente no RPi) por multicast `239.255.0.1` e o TP-Link derrubava → **0 Hz na VM**.
     - Com `AllowMulticast=false` (`ROBOT_DISABLE_MULTICAST=true`, salvo em `cin_check_semmulticast_20261218.txt`): `/tb1/scan` chegou a **6,5–6,8 Hz**, **mas** a base Create 3 (`192.168.50.100`, porta efêmera `47030`, não `7410`) só é descoberta via SPDP multicast → `/tb1/odom` sumiu.
     - **Solução definitiva validada — `<AllowMulticast>spdp</AllowMulticast>`** (`/tmp/fleet_dds/spdp_test.xml` com `Peers` `.11` e `.100`, `MaxMessageSize 1400B`, `FragmentSize 1300B`, `DontRoute true`, `ROBOT_DDS_DISCOVERY_SEC=18`): mantém SPDP multicast para descobrir o Create 3 e força **todos os dados** em unicast → `/tb1/scan` e `/tb1/odom` simultâneos sem perda!
  2. **Base Create 3 & relógio NTP:** enquanto `Docked`, o Create 3 mostrou `IMU`/`Mouse` sem eventos, parou de anunciar `/tb1/odom` e tinha relógio atrasado ~115 dias (`2026-08-25`). Retirando o robô da base, sincronizando o RPi sem atraso de digitação de senha (via SSH `ControlMaster` `/tmp/tb4.sock`) e reiniciando `chrony` (`allow 192.168.186.0/24`, `local stratum 10`), o Create 3 (`192.168.186.2`) sincronizou via NTP com o RPi (`chronyc clients`: 2 msgs, `Drop 0`).
- **Marco histórico — 1ª conexão completa ponta a ponta no TurtleBot4 físico (~15h00):**
  - **`make cin-check`:** **14/14 `[OK]`** (`fleet_ws/collections/cin_check_20261218.txt`) — **22 nós descobertos**, `/tb1/scan` **6,8 Hz** (relógio **`+0,214 s`**), `/tb1/odom` **19,6 Hz** (relógio **`+0,054 s`**), `TF odom → base_link` OK.
  - **Fleet UI web (`http://localhost:5173`, `robot_mode=true`, ROS 2 Humble):** **15/15 checks OK**, `Nav2 ON`, AMCL publicando `map → odom` (`x 1.021 | y 16.617 | yaw -8.6°`), planta `hall_cin_v4` carregada e **giro de confirmação `robot_wiggle` executado fisicamente no TurtleBot4** (*"O robô girou um pouquinho: conexão confirmada"*).
- **Bugs de campo corrigidos ao vivo (sem rebuild da imagem Humble):**
  - **`fleet_ws/src/fleet_data_collector/fleet_data_collector/main.py` (`7bed732`):** em ROS 2 Humble, `TopicMetadata` aceita 4 argumentos `(name, type, "cdr", "")` (Jazzy aceita 5 com `topic_id` e lista de QoS); antes o `sensor_collector` morria no `enable_collection`. Corrigido com fallback `try/except TypeError` (funciona em Jazzy e Humble) e copiado para o container rodando.
  - **Mapa/zoom no MacBook (`useMapCanvas.js`, `MapView.jsx`, `MapToolbar.jsx`):** corrigido reset automático de zoom no `ResizeObserver` a cada 200 ms (`userZoomedRef`), adicionados botões **`🎯 Perto`**, **`＋`** e **`－`**, e liberado arrasto do mapa com clique esquerdo normal (`didDragRef > 5 px`).
- **Primeiras navegações autônomas reais + bags SQLite3 gravados (~15h21–15h55):**
  - Na sala aberta com `hall_cin_v4`, AMCL puxou a pose por divergência das paredes da sala vs. corredor do Hall (`2026-12-18_18-41-40_750507_e6b9fe20`, 5,8 MB).
  - Trocado `ROBOT_MAP=cbsoft_open` (`start_pose = [0, 0, 0]`, `Pose inicial = 0.01, 0, 0` para forçar `--initial-pose` em cada replay) mantendo o LiDAR real no `local_costmap`.
  - **Corrida validada `sala_1m_15esq_1m` (`1 m` → `15°` esq. → `1 m`):** bag `2026-12-18_18-54-32_295577_c5376762` (**1,37 MB**, **19,2 s**): `/odom` **335 msgs · 2,029 m**, `/scan` **125 frames · 1.000 raios/frame**, `/amcl_pose` **9 msgs**; ponto final coincidiu com o alvo `(1.97, 0.26)`.
  - Geradas figuras reais em `fleet_ws/collections/`: `scan_trajetoria_2026-12-18.png` (20.736 pts LiDAR + trajetória `/odom` vs. rota planejada) e `arquitetura_campo_2026-12-18.png` (diagrama completo de módulos).
  - Criada rota em "L" `fleet_ws/routes/default/sala_L_1m_dir.yaml` (`1 m` frente → `90°` direita → `1 m` direita) para próximas voltas / série repetida.
- **Fechamento pós-campo (18/12, ~17h10):**
  - **Código (`fix/revisao-teste-sexta` @ `7fc9cef`):** suporte nativo a `ROBOT_DDS_ALLOW_MULTICAST=spdp` em `cyclone_unicast.py`, `docker-compose.robot.yml` e alvos `cin-*` do `Makefile` (já com `ROBOT_PEERS=192.168.50.100`, `spdp` e `discovery=18 s`); P12–P15 + Sessão 2026-12-18 registrados em `docs/ufpe/REGISTRO-PROBLEMAS.md`; **71/71 testes verdes** (`59` Python + `12` Vitest).
  - **Dissertação (`fleet-ui`, branch `dissertacao-revisao-2026-12-15` @ `1f67e97`):** adicionada Seção 8.9 (*Validação em Hardware Real no CIn-UFPE — Sessão de 18/12/2026*) com tabela dos 5 bags SQLite3, métricas da corrida `sala_1m_15esq_1m` (2,029 m em 19,2 s, erro final **8,46 cm**, RMSE lateral **7,43 cm**, máx. 19,01 cm) e **3 figuras acadêmicas** (`campo_ufpe_arquitetura.pdf`, `campo_ufpe_dds_diagnostico.pdf`, `campo_ufpe_lidar_trajetoria.png`), mais ajustes honestos no Cap. 9, Resumo e Abstract. Compilado com 0 erros (`tectonic`) e salvo em `~/Downloads/dissertacao_overleaf_2026-12-18.zip` (44 arquivos, 1,6 MB) e `~/Downloads/dissertacao_2026-12-18.pdf` (1,4 MB).
  - **Pendente para próxima ida ao CIn:** série controlada repetida ($N \ge 5$) com fita métrica no corredor `hall_cin_v4`, corrida completa de 95 m com BLE embarcado e avaliação qualitativa H4/SUS com as colaboradoras; lembrar que o XML do robô mantém `.103` + `.102` + `1400B/1300B` (backup em `.bak-20261218`).

### 2026-12-17 — Preparação final para o teste solo de 18/12

- **Escopo mudou: o Eduardo vai SOZINHO** (ele + TurtleBot4 + MacBook). Sem Bia e Fernanda, então **sem Parte B (T1–T3) nem Parte C (SUS)**. A H4 continua honestamente "não avaliada" nesta sessão.
- Foco de 18/12: (a) validar DDS unicast + MaxMessageSize/FragmentSize + pré-voo no hardware (`make cin-diag`, guardando `IpReasmFails` antes e depois; `make cin-check` com 0 falhas); (b) Parte A da ficha: série curta repetida (mín. 3, meta 5, ideal 10), START com fita em "L" + seta, **distância ao "X" medida com fita métrica**, robô volta ao START à mão; (c) se (b) rodar limpo, pelo menos 1 volta completa do `percurso_cbsoft` (~95 m) para comparar simulação × real.
- Ambiente validado offline em 17/12 no MacBook: VM `fleet-cin` sobe em 23 s, `lima0` com 0% de perda, `fleet-ui:humble` (4,51 GB) local, 15 GB livres; `/api/robot/status` com `robot_mode: true`, `hall_cin_v4`, START `[1.022, 16.616, 0.0]`. Repos: `fleet-ui-ufpe` @ `6c736d2`, `fleet-ui-ufpe-2` @ `d0ce920`, `fleet-ui-dissertacao` @ `d578a75`.
- No robô: backup `/etc/turtlebot4/cyclonedds_rpi.xml.bak-20261218`; adicionar `<Peer>` com o IP do `lima0` + MaxMessageSize 1400B / FragmentSize 1300B em `<General>`; manter `usb0`/`wlan0`; reiniciar o serviço `turtlebot4`; restaurar o `.bak` no fim se precisar.
- Depois: o Eduardo manda os bags SQLite3 de `collections/default/`, as saídas de `cin-diag`/`cin-check` e a tabela da fita métrica. A análise usa `bag_to_nav_csv.py` + **desvio lateral sobre `/amcl_pose`** + erro final da fita (lição de 16/12: não confiar só no RMSE em tempo normalizado com AMCL a ~1 Hz). Preencher a Seção 8.9 e ajustar o Cap. 9 na branch `dissertacao-revisao-2026-12-15`.
- **Noite de 17/12, ajustes finais no MacBook** (sem mudança de código; repo em `01bf8c8`):
  - Confirmado no código o giro ao conectar: `robot_link.py` chama `robot_wiggle.py` ao ficar `ready` (~10° e volta, 0,8 s), via `relay_cmd_vel` `/cmd_vel` → `/tb1/cmd_vel`. Se não girar, ver a linha "sinal" no log do painel.
  - Ensaio da VM `fleet-cin` OK. Comandos de amanhã em 6 blocos copia-e-cola num único Terminal, com `tee` gravando `fleet_ws/collections/cin_diag_20261218.txt` e `cin_check_20261218.txt`.
  - **Internet simultânea via USB do iPhone** (`en12` acima de `en0` na ordem de serviços; `default → en12`). O Wi-Fi `en0` → `lima0` fica só na TurtleLab (a sub-rede 192.168.50.0/24 continua saindo por `en0`).
  - Bancos e agentes de boot desligados no Mac (postgresql@14, Postgres.app, redis, mongod; LaunchAgents antigos movidos para `~/Library/LaunchAgents_disabled/`). Reativar depois se outros projetos precisarem.
- Riscos levantados pelo Claude (VPS) em 17/12: alcance da Wi-Fi TurtleLab na rota de 95 m (o Nav2 roda no Mac, então perder a rede = perder o controle); operação solo (o Mac fica longe do robô); AMCL depois de carregar o robô à mão (reenviar a Pose inicial a cada volta); a série curta precisa de rota gravada antes.

### 2026-12-16 — Revisão da dissertação + campanha longa na VPS (sessão Claude na VPS)

> Seção atualizada ao longo da sessão. Última atualização: 16/12 20h35 (Recife).

- **Crítica da dissertação** (branch `dissertacao-revisao-2026-12-15` do repo `fleet-ui`): o tema é repetibilidade de navegação (o BLE é só estudo de caso). Pontos fracos: a campanha principal tem **0,83 m / 17 s**, a simulação parte de pose idêntica (10⁻¹⁸ m), o limiar de 25 cm é frouxo para essa rota, a **H4 não foi medida** e a Tab. 3.1 só comparava com não concorrentes.
- **Branch `dissertacao-melhorias-2026-12-16`** (repo `fleet-ui`, commit `67e7958`, no GitHub; clone na VPS em `~/apps/fleet-ui-dissertacao-vps`). Compila sem erros, 117 págs.:
  - nova **Seção 4.1 "Visão Geral Intuitiva"** (Docker, compose em camadas, `make cin-*`, DDS unicast, XML comentado);
  - **Tab. 3.1** com Open-RMF, Arena-Rosnav 2.0, BARN e MRPB (refs conferidas em arXiv/DBLP) e parágrafo de comparação reescrito;
  - fora a epígrafe "de Max Planck"; "crise" → "problema de orquestração experimental"; "frota heterogênea" → "um ou mais robôs"; H1 curta; contribuições de engenharia em 3 itens; resumo com Jazzy (sim) / Humble (robô).
  - Falta o Eduardo revisar e decidir se faz merge na branch dele / sobe no Overleaf.
- **Ficha da sexta 18/12** (`~/apps/dissertacao-rascunhos/ficha_sexta_18_12.pdf`, 3 págs., complementa o roteiro): Parte A = 5–10 voltas iguais com START marcado com fita e **distância ao ponto final medida com fita métrica**; Parte B = tempos T1–T3 da Bia e da Fernanda + pedidos de ajuda (evidência para H4); Parte C = **questionário SUS** (imprimir 2×).
- **Campanha longa na VPS (simulação, domínio 42)**: rota `percurso_cbsoft` (~96 m, ~387 s) × 10 replays com relaunch completo por replay, mundo `cbsoft_open` + AMCL.
  - Script temporário fora do repo: `~/apps/campanha-longa/run_relaunch_cbsoft.py` (cópia de `run_relaunch_campaign.py` com `world:=cbsoft_open localization:=amcl headless:=True` e timeouts maiores). Log: `~/apps/campanha-longa/run.log`.
  - 1ª tentativa gravou só `/odom` (sem posição no mapa nem ground truth): guardada em `fleet_ws/collections/campanha_longa_2026-12-16_sem_gt/`. Prévia com 2 voltas: RMSE vs ref. **82,8 cm** e erro final **1,10 m** em `/odom` (inconclusivo, porque é odometria pura em 96 m).
  - 18h55: volta 1 da 2ª tentativa OK, com o bag contendo `/amcl_pose` (398 msgs) e `/ground_truth_pose_clean` (23.040 msgs). Previsão de fim das 10 voltas: ~20h10.
  - **2ª tentativa (em andamento)** grava `scan odom imu amcl_pose ground_truth_pose_clean`; saída em `fleet_ws/collections/campanha_longa_2026-12-16/`, análise automática com `--trajectory-topic amcl_pose`. Comparar também com ground truth (`analyze_ground_truth_campaign.py`).
  - Pegadinhas: `collections/default` é do root (rodar o contêiner como root e fazer `chown 1000:1000` no fim); o `experiment_repeatability.py` em modo AMCL precisa de `amcl_pose` explícito em `--topics` (`/pose` vem vazio).
- **RESULTADO da campanha longa (10/10 voltas OK, ~20h10)**, com análise própria em `~/apps/campanha-longa/analise_longa.py` (saída `analise_longa.json`) e figura `figura_longa.py` → `overlay_longa_gt.png`. Contra o `replay_01`, N=9, IC 95%:
  - Ground truth: RMSE (tempo normalizado, métrica de QA2) **10,99 cm [9,76; 12,21]**, máx. 13,42; desvio lateral (cross-track) RMSE **7,67 cm**; maior desvio pontual 30,17 cm (na curva); erro final **3,93 cm**. Duração 401,9 ± 3,3 s (CV 0,81%). Caminho 96,11 m.
  - Pelo AMCL: RMSE em tempo normalizado **41,59 cm**, inflado porque `/amcl_pose` sai a ~1 Hz com saltos; o desvio lateral pelo AMCL (7,37 cm) bate com o GT. AMCL vs GT: erro médio de 18,2 cm por volta.
  - Conclusão: **H2 vale também em 96 m** (tudo < 25 cm). Lição: em rota longa com AMCL, usar desvio lateral ou GT, e não o RMSE em tempo normalizado do `analyze_runs.py` sobre `amcl_pose`.
  - Entrou no Cap. 8 como `\subsection{Campanha Complementar em Rota Longa}` (`sec:res_rota_longa`, Tab. 8.6, Fig. 8.4) na branch `dissertacao-melhorias-2026-12-16` (fleet-ui), 118 págs., compila limpo.
- **20h30: o Eduardo aprovou.** A branch dele `dissertacao-revisao-2026-12-15` (fleet-ui) avançou em fast-forward `f83820e` → `d578a75` e já contém tudo. Zip para o Overleaf (41 arquivos, sem `referencias_pdfs/` e `.md`, testado compilando do zero) em `~/apps/dissertacao-rascunhos/dissertacao_overleaf_2026-12-16.zip`, mais o PDF `dissertacao_2026-12-16.pdf` (118 págs.). **No Mac: `git pull` na worktree `fleet-ui-dissertacao` antes de editar.**
- **Próximo passo**: subir o zip no Overleaf e mandar o PDF ao Breno; depois do teste de 18/12, preencher a Seção 8.9 com os dados reais (ficha: voltas + fita métrica + SUS). Opcional: levar `analise_longa.py` (desvio lateral) para `fleet_ws/scripts/`.
- (antigo) Próximo passo: terminar a campanha → RMSE (AMCL e ground truth) → decidir se entra no Cap. 8 (cenários: erro < 25 cm reforça H2; > 25 cm vira análise do crescimento do erro e reforça H3).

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
