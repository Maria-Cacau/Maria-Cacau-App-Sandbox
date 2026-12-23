> Este repo é parte de um projeto maior. Contexto do projeto como um todo (outros repos, CBL) fica
> no `AGENTS.md` da pasta que contém este repo — se estiver disponível localmente, ler primeiro.

## Padrões de projeto

Arquitetura, convenções de código, decisões fechadas e fluxo de git não ficam aqui: o dono delas é o repositório
[`Maria-Cacau-Docs`](https://github.com/Maria-Cacau/Maria-Cacau-Docs) (índice no `README.md` dele). Aqui ficam só
setup, build e packaging deste repo (`.ai/`). Status de demanda e backlog vivem nos cards do Notion.

## Finalizar demanda

Quando o usuário pedir "finalizar a demanda" (ou variações), executar sempre:
1. Atualizar os arquivos em `.ai/` que forem afetados pelas mudanças da sessão (só o que é específico deste repo —
   setup, build, packaging; arquitetura e decisão de projeto vão em `Maria-Cacau-Docs`)
2. Branch, commit, título, corpo e labels do PR seguem a skill `git-flow` do plugin `maria-cacau` (regras em
   `Maria-Cacau-Docs/workflow/git.md`); o PR é aberto por ela, não entregue como texto para copiar
3. Verificar se há perguntas pertinentes para atualizar no CBL — regra completa no `AGENTS.md` da pasta que contém
   este repo

A ordenação dos imports (ruff) e a atualização do grafo (`graphify update .`) não são manuais — o workflow `code-standardize` roda os dois
automaticamente a cada push na `develop` e nas branches de épico `epic/**`. Não rodar nenhum dos dois manualmente ao
finalizar; o CI resolve. Só rodar `ruff check --select I --fix` manual se o usuário pedir explicitamente antes disso.

Um PR roda um workflow só, o `pr` (`.github/workflows/pr.yml`): `Verify` → `Tests` e `Evidence` → `Result`, o único
check obrigatório. O job `Evidence` exige a evidência do Notion aprovada e preenche o PR na evidência; o
`pre-merge.yml` só recebe o aviso do Notion e repete esse job. A exceção é o PR para a `main`, que também roda o
`regression.yml` (a regressão da release, com `Result` próprio; em PR que não é de `release/*` ele termina verde na
hora).

Nunca trazer código de outras branches.

## graphify

This project has a graphify knowledge graph at graphify-out/.

Rules:
- Before answering architecture or codebase questions, read graphify-out/GRAPH_REPORT.md for god nodes and community structure
- If graphify-out/wiki/index.md exists, navigate it instead of reading raw files
- For cross-module "how does X relate to Y" questions, prefer `graphify query "<question>"`, `graphify path "<A>" "<B>"`, or `graphify explain "<concept>"` over grep — these traverse the graph's EXTRACTED + INFERRED edges instead of scanning files
- Don't run `graphify update .` manually — o workflow `code-standardize` já roda isso automaticamente a cada push na `develop`. Só rodar manual se o usuário pedir explicitamente antes disso.
