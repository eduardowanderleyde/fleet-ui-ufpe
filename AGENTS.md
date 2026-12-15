# Instruções do agente · `fleet-ui-ufpe`

Este repositório é o **Fleet UI** configurado para o teste de conectividade **BLE** com o **TurtleBot4** no CIn-UFPE (mapa `hall_cin_v4`, percurso em "L" de ~96 m).
As usuárias (**Bia** e **Fernanda**) rodam simulação, robô real e análise de RSSI — responda sempre em **português do Brasil**, de forma direta e com o comando pronto.

## 1. Regras de segurança (obrigatórias)

1. **Nunca rode `make robot-*`** nem comandos que publiquem em `/cmd_vel`, enviem navegação ou movam o robô sem confirmação explícita de uma pessoa.
2. **Parada de emergência é física.** O botão **■ Parar** da tela cancela a navegação, mas o robô ainda anda ~3 s (~80 cm). Nunca trate o botão da tela como parada de emergência.
3. **Domínios ROS separados:** simulação = domínio **42**; robô real = domínio **0**. Não mude esse padrão (evita que a simulação comande um robô real na mesma rede).
4. **Giro ao conectar ("wiggle"):** ao conectar no painel Robô real, o robô gira ~10° e volta no lugar. É intencional (`ROBOT_CONNECT_WIGGLE=false` desliga).
5. **Não apague dados da dissertação:** nunca remova arquivos em `fleet_ws/collections/` nem em `fleet_ws/agent_runs/`.
6. **Script original das testadoras:** não altere `fleet_ws/scripts/cbsoft/nav_3points.py` sem autorização do Eduardo (afeta a comparação com o artigo CBSoft 2026).
7. **Não invente resultados no robô real:** o que ainda não foi testado no TurtleBot4 fica marcado como "a testar".

## 2. Comandos certos

### Simulação (ROS 2 Jazzy, domínio 42)

```bash
make docker-build                     # só na 1ª vez (15–30 min, com internet)
make cbsoft-up                        # sobe simulação e abre http://localhost:5173
make cbsoft-up CBSOFT_DOMAIN=57       # se alguém na rede já usar o domínio 42
make cbsoft-run                       # roda o nav_3points.py original em 2º terminal
make docker-down                      # desliga os contêineres (após Ctrl+C)
```

### Análise de RSSI

```bash
make cbsoft-csv                       # converte a gravação MCAP mais recente para CSV
make cbsoft-analise NAV=collections/cbsoft/<nav>.csv NRF="collections/cbsoft/nrf/<log>.txt"
```

- Coloque o log do nRF Connect dentro de `fleet_ws/collections/cbsoft/nrf/`.
- O gráfico `.png` é gerado ao lado do CSV.

### Robô real (ROS 2 Humble, domínio 0, `/tb1`)

Use **sempre os alvos `*-humble`**. Os alvos antigos `make robot-check`, `make robot-up` e `make robot-up-terminal` são em Jazzy e **não funcionam** com o robô do CIn.

```bash
# Antes de conectar na Wi-Fi TurtleLab (ela não tem internet):
git pull
make robot-build-humble               # só na 1ª vez (15–20 min)

# Na Wi-Fi TurtleLab (robô 192.168.50.11, namespace /tb1):
make cin-diag                         # diagnóstico DDS (equivalente a robot-dds-diag-humble)
make cin-check                        # checagem pré-voo só leitura (equivalente a robot-check-humble)
make cin-up                           # sobe Fleet UI contra o /tb1 (equivalente a robot-up-humble)
make cin-up-terminal                  # plano B pelo terminal (equivalente a robot-up-humble-terminal)
# (Aceitam PC_IP=192.168.50.xxx e ROBOT_DDS_TRACE=1 se precisar.)
```

- Na TurtleLab o multicast DDS não chega ao PC: além do `ROBOT_IP` no PC (unicast automático), o IP do PC precisa estar em `<Peers>` no `/etc/turtlebot4/cyclonedds_rpi.xml` do robô, com backup antes. Guia completo: `docs/ufpe/robo_real_unicast.md`.

## 3. Rotina de cada sessão (`docs/ufpe/REGISTRO-PROBLEMAS.md`)

- **Antes:** `git pull` (com internet), anotar `git log -1 --oneline`, conferir `<Peers>` e relógio no robô, desligar outro Nav2 (`docker stop ttb4`), gravar a tela.
- **Durante:** registrar todo problema em `docs/ufpe/REGISTRO-PROBLEMAS.md`, marcando **FLEET UI** (bug/tela/doc do software) ou **PROJETO** (robô, rede, celulares, PC Windows).
- **Depois:** **antes** de rodar `make docker-down`, conferir e copiar `fleet_ws/collections/` e `fleet_ws/agent_runs/`.

## 4. Problemas conhecidos (respostas rápidas)

- **"Network is unreachable" ou "list of world names" sem parar:** a rede mudou com a simulação ligada ou o Gazebo caiu na subida. Solução: `Ctrl+C`, `make docker-down` e `make cbsoft-up` (conecte na rede antes de ligar).
- **Repetir uma corrida na simulação:** `Ctrl+C` e `make cbsoft-up`. A volta automática ao START pela tela ainda não foi validada numa rota de 96 m.
- **Tela não conecta / "Nenhum nó do robô descoberto":** confira em ordem:
  1. Usou `robot-up-humble` / `robot-check-humble` com `ROBOT_NAMESPACE=tb1` e `ROBOT_IP=192.168.50.11`?
  2. O PC responde `ping 192.168.50.11` na Wi-Fi `TurtleLab`?
  3. O IP atual do PC está em `<Peers>` no `/etc/turtlebot4/cyclonedds_rpi.xml` do robô (`docs/ufpe/robo_real_unicast.md`)?
  4. Outro Nav2 está desligado (`docker stop ttb4`) e o relógio do robô está sincronizado?
- **`git pull` falha por permissão em `fleet_ws` (P07):** pastas criadas pelo Docker como `root` (`sudo chown -R $USER:$USER fleet_ws`).
- **Conversas antigas do agente sumiram da tela (P05):** os arquivos continuam salvos em `fleet_ws/agent_runs/`; apenas a tela ainda não lista o histórico.
- **Primeiras linhas do CSV com pose `(0, 0)`:** o `nav_3points.py` assina `/amcl_pose` com QoS `VOLATILE` (o AMCL usa `TRANSIENT_LOCAL`). O script de análise já descarta linhas `(0, 0)`.
- **Disco cheio no build (P08):** as duas imagens somam ~12 GB (`docker builder prune` libera cache).

## 5. Onde consultar mais

- Roteiro do dia (checklist): `docs/ufpe/Roteiro_teste_CIn.pdf`
- Manual completo: `docs/ufpe/Manual_FleetUI_teste_BLE.pdf`
- Guia do robô real e unicast DDS: `docs/ufpe/robo_real.md` e `docs/ufpe/robo_real_unicast.md`
- Registro de problemas: `docs/ufpe/REGISTRO-PROBLEMAS.md`
- Em caso de dúvida sobre o experimento, o robô ou os scripts das testadoras, pergunte ao Eduardo.
