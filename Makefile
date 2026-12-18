COMPOSE ?= docker compose

# ROS_DISTRO: jazzy (simulação, padrão) ou humble (robô real TurtleBot4).
# O robô usa Humble e não é compatível com Jazzy via DDS.
#   make robot-build-humble
#   make robot-up-humble ROBOT_NAMESPACE=tb1 ROBOT_IP=192.168.50.11
ROS_DISTRO ?= jazzy

# Percurso do experimento BLE do CBSoft'26 num mundo aberto (ver fleet_ws/scripts/cbsoft/).
# HEADLESS: sem a janela do Gazebo (o frontend mostra o robô); com ela a CPU
# satura e o Nav2 aborta trajetos longos.
# NAV2_*: rota de ~95 m precisa de mais folga no BT e de A* no planner
# (ver _make_nav2_params em turtlebot4_sim.launch.py).
# NAV2_CONTROLLER=dwb troca o MPPI do Jazzy pelo DWB do TurtleBot4 no Humble, o
# do artigo. Ainda não testado: o padrão continua MPPI
# (`make cbsoft-up NAV2_CONTROLLER=dwb` ou `make robot-up NAV2_CONTROLLER=dwb`).
NAV2_CONTROLLER ?=
# Domínio ROS próprio: com o padrão (0) a simulação se mistura, na mesma rede,
# com TurtleBot4 reais (que também usam 0) — o Nav2 simulado poderia comandar
# um robô de verdade. Troque com `make cbsoft-up CBSOFT_DOMAIN=<n>`.
CBSOFT_DOMAIN ?= 42
CBSOFT_ENV = ROS_DOMAIN_ID=$(CBSOFT_DOMAIN) WORLD=cbsoft_open LOCALIZATION=amcl HEADLESS=True \
	NAV2_DEFAULT_SERVER_TIMEOUT_MS=1000 NAV2_NAVFN_USE_ASTAR=true NAV2_CONTROLLER=$(NAV2_CONTROLLER) \
	X_POSE=1.0216323137283325 Y_POSE=16.61626625061035 YAW=0.0

.PHONY: docker-build docker-up docker-down docker-logs docker-shell docker-check cbsoft-up cbsoft-run cbsoft-csv cbsoft-analise robot-check robot-up robot-up-terminal robot-build-humble robot-check-humble robot-up-humble robot-up-humble-terminal robot-dds-diag-humble cin-diag cin-check cin-up cin-up-terminal

# Fuso local no container: o Timestamp_Legivel do CSV precisa casar com o
# horário do celular (log do nRF Connect), que é local.
TZ_LOCAL := $(shell cat /etc/timezone 2>/dev/null || echo UTC)
# Gravação mais recente, relativa a fleet_ws/ (onde os comandos rodam no container).
LATEST_BAG = $(patsubst fleet_ws/%/,%,$(firstword $(shell ls -td fleet_ws/collections/default/*/ 2>/dev/null)))
# Roda com o usuário do host: assim os CSV/PNG gerados são seus, não do root.
HOST_IDS := $(shell id -u):$(shell id -g)
CBSOFT_RUN = $(COMPOSE) run --rm --no-deps --user $(HOST_IDS) -e HOME=/tmp -e TZ=$(TZ_LOCAL) \
	-v $(CURDIR)/fleet_ws/scripts/cbsoft:/workspace/fleet_ws/scripts/cbsoft:ro -w /workspace/fleet_ws backend
# collections/cbsoft pode ter sido criada pelo root (nav_3points.py roda como
# root no container); devolve só a pasta pro usuário, e só se precisar.
CBSOFT_OWN_DIR = mkdir -p fleet_ws/collections/cbsoft 2>/dev/null; test -w fleet_ws/collections/cbsoft || \
	$(COMPOSE) run --rm --no-deps backend chown $(HOST_IDS) /workspace/fleet_ws/collections/cbsoft

docker-build:
	$(COMPOSE) build

docker-up:
	$(COMPOSE) up

docker-down:
	$(COMPOSE) down

docker-logs:
	$(COMPOSE) logs -f

docker-shell:
	$(COMPOSE) run --rm backend bash

docker-check:
	$(COMPOSE) run --rm backend bash check.sh

# P07: cria antes as pastas montadas no Docker com o usuário do host, evitando
# que o daemon Docker as crie como root e quebre o próximo `git pull`.
ENSURE_FLEET_DIRS = mkdir -p fleet_ws/routes/default fleet_ws/collections fleet_ws/agent_runs fleet_ws/runs_history /tmp/fleet_dds

cbsoft-up:
	$(ENSURE_FLEET_DIRS)
	cp fleet_ws/scripts/cbsoft/percurso_cbsoft.yaml fleet_ws/routes/default/
	$(CBSOFT_ENV) $(COMPOSE) up

cbsoft-run:
	$(COMPOSE) exec -w /workspace/fleet_ws sim bash -c "source /opt/ros/jazzy/setup.bash && source install/setup.bash && python3 -u scripts/cbsoft/nav_3points.py --sim --log-dir collections/cbsoft"

# Gravação do replay (MCAP) → CSV no formato do nav_3points.py, em collections/cbsoft/.
#   make cbsoft-csv                       (gravação mais recente)
#   make cbsoft-csv BAG=collections/default/<pasta> POSE=ground_truth
cbsoft-csv:
	@$(CBSOFT_OWN_DIR)
	$(CBSOFT_RUN) python3 scripts/cbsoft/bag_to_nav_csv.py $(or $(BAG),$(LATEST_BAG)) \
		--route routes/default/percurso_cbsoft.yaml --out-dir collections/cbsoft --pose-source $(or $(POSE),amcl)

# Gráficos RSSI × posição (scripts das autoras do experimento). Os arquivos têm de
# estar dentro de fleet_ws/collections/ (pasta montada no container):
#   make cbsoft-analise NAV=collections/cbsoft/<nav>.csv NRF="collections/cbsoft/nrf/<log>.txt"
cbsoft-analise:
	@$(CBSOFT_OWN_DIR)
	$(CBSOFT_RUN) python3 scripts/cbsoft/analise/sync_rssi_nav.py "$(NAV)" "$(NRF)" \
		--out "$(basename $(NAV))_rssi.png"

# Checagem pré-voo contra o TurtleBot4 real (só escuta, não publica nada).
# O robô do CIn usa domínio 0 e CycloneDDS; ajuste se mudar:
#   make robot-check ROBOT_DOMAIN=0 ROBOT_RMW=rmw_cyclonedds_cpp
#
# ROBOT_NAMESPACE: namespace do robô (ex.: tb1 para /tb1/scan, /tb1/odom).
#   O TurtleBot4 do CIn publica com namespace /tb1:
#   make robot-check ROBOT_NAMESPACE=tb1
#
# ROBOT_IP: IP do robô. Com ele, o PC procura o robô por unicast no DDS, porque
#   na rede do TurtleBot4 do CIn a descoberta por multicast não chega ao PC
#   (19/11/2026). O robô também precisa do IP do PC como peer: ver
#   docs/ufpe/robo_real_unicast.md. ROBOT_UNICAST=false volta ao multicast.
#   PC_IP força a interface; ROBOT_PEERS acrescenta peers (vírgula).
#   ROBOT_DDS_MAX_MSG (padrão 1400B) / ROBOT_DDS_SMALL_MSG=false: evita
#   fragmentação IP sobre Wi-Fi (campo 1/12/2026).
#   ROBOT_DDS_DONTROUTE=false desliga DontRoute (padrão true — manual TB4).
#   ROBOT_DDS_TRACE=1 grava /tmp/fleet_dds/cdds.log (volume /tmp/fleet_dds do host).
#   make robot-check-humble ROBOT_NAMESPACE=tb1 ROBOT_IP=192.168.50.11
ROBOT_DOMAIN ?= 0
ROBOT_RMW ?= rmw_cyclonedds_cpp
ROBOT_NAMESPACE ?=
ROBOT_IP ?=
PC_IP ?=
ROBOT_PEERS ?=
ROBOT_UNICAST ?= true
# Alias legado (mesmo efeito que ROBOT_UNICAST).
ROBOT_DDS_UNICAST ?= $(ROBOT_UNICAST)
ROBOT_DISABLE_MULTICAST ?= false
ROBOT_DDS_ALLOW_MULTICAST ?=
ROBOT_DDS_SMALL_MSG ?= true
ROBOT_DDS_MAX_MSG ?= 1400B
ROBOT_DDS_DISCOVERY_SEC ?= 12
ROBOT_DDS_DONTROUTE ?= true
ROBOT_DDS_TRACE ?= 0

# P09: os alvos antigos em Jazzy não funcionam com o TurtleBot4 Humble do CIn.
# Por padrão eles falham com mensagem clara apontando o equivalente *-humble.
# Para forçar Jazzy (ex.: teste com fake_turtlebot4), passe ALLOW_JAZZY_ROBOT=1.
ALLOW_JAZZY_ROBOT ?= 0

define warn_old_robot_target
	@if [ "$(ALLOW_JAZZY_ROBOT)" != "1" ]; then \
		echo "" >&2; \
		echo "ERRO: 'make $(1)' é o alvo antigo (ROS 2 Jazzy) e não funciona com o TurtleBot4 do CIn (Humble)." >&2; \
		echo "Use o alvo Humble:" >&2; \
		echo "  make $(2) ROBOT_NAMESPACE=tb1 ROBOT_IP=192.168.50.11" >&2; \
		echo "(Se ainda não montou a imagem Humble, rode antes com internet: make robot-build-humble)" >&2; \
		echo "Guia: docs/ufpe/robo_real.md | Para forçar Jazzy mesmo assim: ALLOW_JAZZY_ROBOT=1" >&2; \
		echo "" >&2; \
		exit 2; \
	fi
endef

robot-check:
	$(call warn_old_robot_target,robot-check,robot-check-humble)
	$(COMPOSE) run --rm --no-deps \
		-e ROS_DOMAIN_ID=$(ROBOT_DOMAIN) \
		-e RMW_IMPLEMENTATION=$(ROBOT_RMW) \
		-e ROBOT_NAMESPACE=$(ROBOT_NAMESPACE) \
		-e ROBOT_IP=$(ROBOT_IP) \
		-e PC_IP=$(PC_IP) \
		-e ROBOT_PEERS=$(ROBOT_PEERS) \
		-e ROBOT_UNICAST=$(ROBOT_UNICAST) \
		-e ROBOT_DDS_UNICAST=$(ROBOT_DDS_UNICAST) \
		-e ROBOT_DISABLE_MULTICAST=$(ROBOT_DISABLE_MULTICAST) \
		-e ROBOT_DDS_ALLOW_MULTICAST=$(ROBOT_DDS_ALLOW_MULTICAST) \
		-e ROBOT_DDS_SMALL_MSG=$(ROBOT_DDS_SMALL_MSG) \
		-e ROBOT_DDS_MAX_MSG=$(ROBOT_DDS_MAX_MSG) \
		-e ROBOT_DDS_DISCOVERY_SEC=$(ROBOT_DDS_DISCOVERY_SEC) \
		-e ROBOT_DDS_DONTROUTE=$(ROBOT_DDS_DONTROUTE) \
		-e ROBOT_DDS_TRACE=$(ROBOT_DDS_TRACE) \
		-e ROS_DISTRO=$(ROS_DISTRO) \
		-e TZ=$(TZ_LOCAL) \
		-v $(CURDIR)/fleet_ws/scripts:/workspace/fleet_ws/scripts:ro \
		-w /workspace/fleet_ws backend \
		bash -c "source /opt/ros/$(ROS_DISTRO)/setup.bash && python3 scripts/robot_preflight.py"

# Fleet UI contra o TurtleBot4 real. `make robot-up` sobe só o backend e a tela,
# no domínio e middleware do robô; na tela, o painel "Robô real" recebe o IP,
# confere a rede, roda a checagem pré-voo e liga mapa hall_cin_v4 + AMCL + Nav2
# no PC (Reconectar refaz tudo). ROBOT_IP só preenche o campo da tela:
#   make robot-up ROBOT_IP=192.168.50.11
#
# Com namespace do robô (TurtleBot4 CIn com /tb1/*):
#   make robot-up ROBOT_NAMESPACE=tb1 ROBOT_IP=192.168.50.11
#
# ══════════════════════════════════════════════════════════════════════════════
# ROBÔ REAL: USE HUMBLE (Jazzy não descobre o robô Humble via DDS)
# ══════════════════════════════════════════════════════════════════════════════
#   make robot-build-humble                              # build da imagem (~15-20 min)
#   make robot-check-humble ROBOT_NAMESPACE=tb1 ROBOT_IP=192.168.50.11   # checagem pré-voo
#   make robot-up-humble ROBOT_NAMESPACE=tb1 ROBOT_IP=192.168.50.11
#
# Ao conectar, o robô gira ~10° e volta, no lugar (ROBOT_CONNECT_WIGGLE=false desliga).
ROBOT_CONNECT_WIGGLE ?= true
ROBOT_ENV = ROS_DOMAIN_ID=$(ROBOT_DOMAIN) RMW_IMPLEMENTATION=$(ROBOT_RMW) TZ=$(TZ_LOCAL) \
	NAV2_CONTROLLER=$(NAV2_CONTROLLER) ROBOT_IP=$(ROBOT_IP) ROBOT_CONNECT_WIGGLE=$(ROBOT_CONNECT_WIGGLE) \
	PC_IP=$(PC_IP) ROBOT_PEERS=$(ROBOT_PEERS) \
	ROBOT_UNICAST=$(ROBOT_UNICAST) ROBOT_DDS_UNICAST=$(ROBOT_DDS_UNICAST) \
	ROBOT_DISABLE_MULTICAST=$(ROBOT_DISABLE_MULTICAST) \
	ROBOT_DDS_ALLOW_MULTICAST=$(ROBOT_DDS_ALLOW_MULTICAST) \
	ROBOT_DDS_SMALL_MSG=$(ROBOT_DDS_SMALL_MSG) ROBOT_DDS_MAX_MSG=$(ROBOT_DDS_MAX_MSG) \
	ROBOT_DDS_DISCOVERY_SEC=$(ROBOT_DDS_DISCOVERY_SEC) \
	ROBOT_DDS_DONTROUTE=$(ROBOT_DDS_DONTROUTE) ROBOT_DDS_TRACE=$(ROBOT_DDS_TRACE) \
	ROBOT_NAMESPACE=$(ROBOT_NAMESPACE) ROS_DISTRO=$(ROS_DISTRO)
ROBOT_COMPOSE = $(COMPOSE) -f docker-compose.yml -f docker-compose.robot.yml

robot-up:
	$(call warn_old_robot_target,robot-up,robot-up-humble)
	$(ENSURE_FLEET_DIRS)
	cp fleet_ws/scripts/cbsoft/percurso_cbsoft.yaml fleet_ws/routes/default/
	$(ROBOT_ENV) FLEET_ROBOT_MODE=true BACKEND_START_DELAY=2 $(ROBOT_COMPOSE) up --no-deps backend frontend

robot-up-terminal:
	$(call warn_old_robot_target,robot-up-terminal,robot-up-humble-terminal)
	$(ENSURE_FLEET_DIRS)
	cp fleet_ws/scripts/cbsoft/percurso_cbsoft.yaml fleet_ws/routes/default/
	$(ROBOT_ENV) FLEET_ROBOT_MODE=false $(ROBOT_COMPOSE) up

# ══════════════════════════════════════════════════════════════════════════════
# TARGETS HUMBLE — para o robô real (incompatível com Jazzy via DDS)
# ══════════════════════════════════════════════════════════════════════════════
HUMBLE_IMAGE = fleet-ui:humble

robot-build-humble:
	docker build -f Dockerfile.humble -t $(HUMBLE_IMAGE) .

# Compose override para usar a imagem Humble
HUMBLE_COMPOSE = $(COMPOSE) -f docker-compose.yml -f docker-compose.robot.yml -f docker-compose.humble.yml

robot-check-humble:
	$(HUMBLE_COMPOSE) run --rm --no-deps \
		-e ROS_DOMAIN_ID=$(ROBOT_DOMAIN) \
		-e RMW_IMPLEMENTATION=$(ROBOT_RMW) \
		-e ROBOT_NAMESPACE=$(ROBOT_NAMESPACE) \
		-e ROBOT_IP=$(ROBOT_IP) \
		-e PC_IP=$(PC_IP) \
		-e ROBOT_PEERS=$(ROBOT_PEERS) \
		-e ROBOT_UNICAST=$(ROBOT_UNICAST) \
		-e ROBOT_DDS_UNICAST=$(ROBOT_DDS_UNICAST) \
		-e ROBOT_DISABLE_MULTICAST=$(ROBOT_DISABLE_MULTICAST) \
		-e ROBOT_DDS_ALLOW_MULTICAST=$(ROBOT_DDS_ALLOW_MULTICAST) \
		-e ROBOT_DDS_SMALL_MSG=$(ROBOT_DDS_SMALL_MSG) \
		-e ROBOT_DDS_MAX_MSG=$(ROBOT_DDS_MAX_MSG) \
		-e ROBOT_DDS_DISCOVERY_SEC=$(ROBOT_DDS_DISCOVERY_SEC) \
		-e ROBOT_DDS_DONTROUTE=$(ROBOT_DDS_DONTROUTE) \
		-e ROBOT_DDS_TRACE=$(ROBOT_DDS_TRACE) \
		-e ROS_DISTRO=humble \
		-e TZ=$(TZ_LOCAL) \
		-v $(CURDIR)/backend:/workspace/backend:ro \
		-v $(CURDIR)/fleet_ws/scripts:/workspace/fleet_ws/scripts:ro \
		-w /workspace/fleet_ws backend \
		bash -c "source /opt/ros/humble/setup.bash && python3 scripts/robot_preflight.py"

# Diagnóstico DDS no container Humble (XML unicast + tópicos/nós + rota + nstat).
#   make robot-dds-diag-humble ROBOT_NAMESPACE=tb1 ROBOT_IP=192.168.50.11 PC_IP=192.168.50.103
# Com trace: make robot-dds-diag-humble ... ROBOT_DDS_TRACE=1  → /tmp/fleet_dds/cdds.log no host
robot-dds-diag-humble:
	@test -n "$(ROBOT_IP)" || (echo "Defina ROBOT_IP=... (IP do robô)"; exit 2)
	@mkdir -p /tmp/fleet_dds
	@echo "=== host: sysctl rp_filter / rmem_max ==="
	@sysctl net.ipv4.conf.all.rp_filter net.core.rmem_max 2>/dev/null || echo "(sysctl indisponível)"
	@echo "=== host: nstat ANTES (IpReasm*/IpFrag*) ==="
	@nstat -az IpReasmFails IpReasmReqds IpReasmOKs IpFragOKs IpFragCreates 2>/dev/null || echo "(nstat indisponível — ok)"
	$(HUMBLE_COMPOSE) run --rm --no-deps \
		-e ROS_DOMAIN_ID=$(ROBOT_DOMAIN) \
		-e RMW_IMPLEMENTATION=$(ROBOT_RMW) \
		-e ROBOT_NAMESPACE=$(ROBOT_NAMESPACE) \
		-e ROBOT_IP=$(ROBOT_IP) \
		-e PC_IP=$(PC_IP) \
		-e ROBOT_PEERS=$(ROBOT_PEERS) \
		-e ROBOT_UNICAST=$(ROBOT_UNICAST) \
		-e ROBOT_DDS_UNICAST=$(ROBOT_DDS_UNICAST) \
		-e ROBOT_DISABLE_MULTICAST=$(ROBOT_DISABLE_MULTICAST) \
		-e ROBOT_DDS_ALLOW_MULTICAST=$(ROBOT_DDS_ALLOW_MULTICAST) \
		-e ROBOT_DDS_SMALL_MSG=$(ROBOT_DDS_SMALL_MSG) \
		-e ROBOT_DDS_MAX_MSG=$(ROBOT_DDS_MAX_MSG) \
		-e ROBOT_DDS_DISCOVERY_SEC=$(ROBOT_DDS_DISCOVERY_SEC) \
		-e ROBOT_DDS_DONTROUTE=$(ROBOT_DDS_DONTROUTE) \
		-e ROBOT_DDS_TRACE=$(ROBOT_DDS_TRACE) \
		-e ROS_DISTRO=humble \
		-e TZ=$(TZ_LOCAL) \
		-v $(CURDIR)/fleet_ws/scripts:/workspace/fleet_ws/scripts:ro \
		-w /workspace/fleet_ws backend \
		bash -c 'source /opt/ros/humble/setup.bash && \
			echo "=== env (RMW|CYCLONEDDS|ROS_DOMAIN|ROS_LOCALHOST|ROS_DISCOVERY) ===" && \
			printenv | grep -E "^(RMW|CYCLONEDDS|ROS_DOMAIN|ROS_LOCALHOST|ROS_DISCOVERY)" | sort || true; echo && \
			echo "=== rede ===" && (ip -4 addr 2>/dev/null || hostname -I 2>/dev/null || echo "(ip indisponível nesta imagem)") && echo && \
			echo "=== rota até ROBOT_IP=$(ROBOT_IP) ===" && (ip route get "$(ROBOT_IP)" 2>/dev/null || echo "(ip route indisponível — cyclone_unicast usa fallback socket)") && echo && \
			echo "=== CYCLONEDDS_URI=$${CYCLONEDDS_URI:-} ===" && \
			if [ -n "$${CYCLONEDDS_URI:-}" ]; then \
			  xml="$${CYCLONEDDS_URI#file://}"; \
			  echo "=== XML ($$xml) ==="; cat "$$xml" 2>/dev/null || echo "(arquivo ausente)"; echo; \
			fi && \
			if [ "$${ROBOT_DDS_TRACE:-0}" = "1" ] || [ "$${ROBOT_DDS_TRACE:-}" = "true" ]; then \
			  echo "=== Cyclone Trace → /tmp/fleet_dds/cdds.log (montado do host em /tmp/fleet_dds) ==="; \
			fi && \
			echo "=== ros2 topic list --no-daemon --spin-time 15 ===" && \
			ros2 topic list --no-daemon --spin-time 15 && echo && \
			echo "=== ros2 node list ===" && ros2 node list || true; echo && \
			if command -v ddsperf >/dev/null 2>&1; then \
			  echo "=== ddsperf sanity (2s) ==="; timeout 2 ddsperf sanity || true; \
			  echo "(opcional ping/pong: numactl/ssh no robô → ddsperf pong; no PC → ddsperf ping)"; \
			elif command -v cyclonedds >/dev/null 2>&1; then \
			  echo "=== cyclonedds ps ==="; cyclonedds ps || true; \
			else \
			  echo "=== ddsperf/cyclonedds CLI: não instalados nesta imagem ==="; \
			fi'
	@echo "=== host: nstat DEPOIS (IpReasm*/IpFrag*) — IpReasmFails crescendo = fragmentação ==="
	@nstat -az IpReasmFails IpReasmReqds IpReasmOKs IpFragOKs IpFragCreates 2>/dev/null || echo "(nstat indisponível — ok)"
	@if [ "$(ROBOT_DDS_TRACE)" = "1" ] || [ "$(ROBOT_DDS_TRACE)" = "true" ]; then \
		echo "=== host: cauda /tmp/fleet_dds/cdds.log (se gerado) ==="; \
		tail -n 40 /tmp/fleet_dds/cdds.log 2>/dev/null || echo "(ainda sem /tmp/fleet_dds/cdds.log)"; \
	fi

robot-up-humble:
	$(ENSURE_FLEET_DIRS)
	cp fleet_ws/scripts/cbsoft/percurso_cbsoft.yaml fleet_ws/routes/default/
	$(ROBOT_ENV) ROS_DISTRO=humble FLEET_ROBOT_MODE=true BACKEND_START_DELAY=2 $(HUMBLE_COMPOSE) up --no-deps backend frontend

robot-up-humble-terminal:
	$(ENSURE_FLEET_DIRS)
	cp fleet_ws/scripts/cbsoft/percurso_cbsoft.yaml fleet_ws/routes/default/
	$(ROBOT_ENV) ROS_DISTRO=humble FLEET_ROBOT_MODE=false $(HUMBLE_COMPOSE) up

# ══════════════════════════════════════════════════════════════════════════════
# ATALHOS CIn-UFPE — padrão já preenchido (Humble, /tb1, 192.168.50.11)
# ══════════════════════════════════════════════════════════════════════════════
#   make cin-diag [PC_IP=192.168.50.xxx] [ROBOT_DDS_TRACE=1]
#   make cin-check [PC_IP=192.168.50.xxx]
#   make cin-up [PC_IP=192.168.50.xxx]
#   make cin-up-terminal [PC_IP=192.168.50.xxx]
CIN_NAMESPACE ?= tb1
CIN_ROBOT_IP ?= 192.168.50.11
CIN_CREATE3_IP ?= 192.168.50.100
CIN_DEFAULTS = ROBOT_NAMESPACE=$(or $(ROBOT_NAMESPACE),$(CIN_NAMESPACE)) \
	ROBOT_IP=$(or $(ROBOT_IP),$(CIN_ROBOT_IP)) \
	ROBOT_PEERS=$(or $(ROBOT_PEERS),$(CIN_CREATE3_IP)) \
	ROBOT_DDS_ALLOW_MULTICAST=$(or $(ROBOT_DDS_ALLOW_MULTICAST),spdp) \
	ROBOT_DDS_DISCOVERY_SEC=$(or $(ROBOT_DDS_DISCOVERY_SEC),18)

cin-diag:
	@$(MAKE) --no-print-directory robot-dds-diag-humble $(CIN_DEFAULTS)

cin-check:
	@$(MAKE) --no-print-directory robot-check-humble $(CIN_DEFAULTS)

cin-up:
	@$(MAKE) --no-print-directory robot-up-humble $(CIN_DEFAULTS)

cin-up-terminal:
	@$(MAKE) --no-print-directory robot-up-humble-terminal $(CIN_DEFAULTS)
