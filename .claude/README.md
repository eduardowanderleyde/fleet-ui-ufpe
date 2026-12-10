# Agentes e comandos do Claude Code

Esta pasta é lida pelo Claude Code quando ele é aberto na raiz do repositório.
Não precisa instalar nada: deu `git pull`, está valendo.

Recortado do [ECC (affaan-m/ECC)](https://github.com/affaan-m/ECC), commit
`4adeee6`, licença MIT. Sem hooks e sem scripts: são só arquivos Markdown.

## Comandos

| Comando | Quando usar |
|---|---|
| `/plan <o que fazer>` | Antes de uma mudança grande. Gera o plano e espera você confirmar antes de mexer no código |
| `/code-review` | Antes de abrir PR. Revisa as mudanças locais; `/code-review 4` revisa o PR #4 |
| `/build-fix` | Quando o `npm run build` ou o `colcon build` quebrar |

## Agentes

Só rodam quando alguém pede (ex.: "usa o security-reviewer no backend/main.py").

| Agente | Para quê |
|---|---|
| `planner` | Plano para mudanças que cruzam frontend, backend e ROS (usa Opus, gasta mais) |
| `code-reviewer` | Revisão geral |
| `react-reviewer` | Componentes em `frontend/src` (hooks, render, acessibilidade) |
| `python-reviewer` | Código em `backend/`, `tests/` e `fleet_ws/` |
| `fastapi-reviewer` | Rotas e WebSockets do `backend/main.py` |
| `security-reviewer` | Endpoints, WebSocket, entrada do usuário, segredos |
| `silent-failure-hunter` | `except` vazios, erros engolidos, fallbacks perigosos |
| `build-error-resolver` | Corrige build com o menor diff possível |
| `tdd-guide` | Escreve o teste antes da implementação |

## Skills

Carregadas pelo Claude quando o assunto aparece: `react-patterns`,
`frontend-patterns`, `accessibility`, `python-patterns`, `python-testing`,
`fastapi-patterns`, `security-review`, `tdd-workflow`, `verification-loop`.

## Ajustes em relação ao original

- Os agentes não se chamam sozinhos: as descrições originais diziam
  "MUST BE USED / PROACTIVELY", o que gastava cota a cada edição.
- Saíram as peças de TypeScript (o frontend é JavaScript) e entraram as de
  Python e FastAPI.
- `tdd-workflow`: o passo que rodava um script do ECC virou uma instrução
  simples. Referências a comandos e regras que não vieram foram removidas.
