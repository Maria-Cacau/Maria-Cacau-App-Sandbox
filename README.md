# MC-Backend

Backend do app Maria Cacau como módulo Python, publicado no PyPI como `maria-cacau-backend`. O app chama as rotas em
processo; a referência da API fica em [maria-cacau.github.io/MC-Backend](https://maria-cacau.github.io/MC-Backend/).

## Estrutura

| Caminho | O que é |
|---|---|
| `src/maria_cacau_backend/` | Código do back |
| `src/maria_cacau_backend/testing/` | Dublês públicos dos serviços externos (planilha, Meta, ViaCEP), para os testes do app |
| `openapi.yaml` | Descrição OpenAPI 3.1 das rotas, escrita à mão; rota nova entra aqui junto com o código |
| `redocly.yaml` | Regras do lint da spec |
| `docs/api/` | Páginas da referência, publicadas no Pages a cada release: `index.html` (escolha), `scalar/` e `swagger/`, as duas lendo a mesma spec |
| `tests/` | Testes unitários |
| `tools/sheet/` | Gerador da planilha de teste no Google ([README](tools/sheet/README.md)); não é instalado com o pacote |
| `graphify-out/` | Grafo do código (`graph.json`, `GRAPH_REPORT.md`), atualizado pelo bot no PR |

## CI

| Workflow | Quando | O que faz |
|---|---|---|
| `pr.yml` | PR pronto para review | `module-pipeline`: título, auditoria, ruff, lint da spec, testes, evidência; `pipeline / Result` é o check exigido |
| `release.yml` | Merge na `main` | Release pelo tipo do título, publicação no PyPI e da referência no Pages |
| `code-standardize.yml` | PR pronto para a `main`, push em `epic/**` | Ordena os imports com o Ruff e atualiza o grafo, com commit do bot na própria branch |
| `dev-release.yml` | Manual | Pre-release `X.Y.Z-dev.N` no GitHub, para testar no app antes da oficial |

## Como rodar

```bash
# Instala o pacote com as dependências de teste
python -m pip install -e ".[test]"

# Roda os testes
python -m pytest

# Confere a spec
npx --yes @redocly/cli lint openapi.yaml
```
