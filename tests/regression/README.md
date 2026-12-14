# Regressão da release

Tudo da [regressão de release](https://github.com/Maria-Cacau/Maria-Cacau-Actions#regressão-do-app-release) está aqui: o motor,
os testes do motor, os cenários e os dados de teste. O `Maria-Cacau-Actions` guarda só o workflow que ordena os jobs
(`Scenarios -> Build + Installer -> Regression -> Validate -> Approval -> Result`) e roda o `engine/cli.py` deste checkout.
O workflow chamador é o `.github/workflows/regression.yml`; só um PR de uma branch `release/*` para a `main` faz o trabalho.

| Caminho | O que é |
|---|---|
| `engine/` | O motor: ler os cenários do Notion, dirigir o app, validar, relatório, veredito, aceitar imagens. `engine/tests/` são os testes dele (`python engine/cli.py selftest`, pacotes fixados em `engine/requirements-linux.txt`) |
| `scenarios/mcbdd_<n>.py` | O teste de um cenário: uma função `test_*` com `@scenario(...)`, um `ctx.step` por linha Dado/Quando/Então |
| `registry.json` | Cenário → função de teste e hash do texto para o qual ele foi escrito |
| `vocabulary.json` | Como o texto nomeia um valor (`counts`, `flags`) e como o relatório o chama (`labels`) |
| `states.py` | Estados de início declarados, com o reset que evita reabrir o app |
| `screens.py` | Leituras e ações da tela de Produtos e o que toda tela usa (abas, copiar, diálogos de arquivo, cliques por posição) |
| `screens_deliveries.py`, `screens_settings.py`, `screens_meta.py`, `screens_opening.py`, `screens_meta_world.py` | O mesmo para Entregas, Configurações, Meta e a abertura do app |
| `reading.py`, `ocr.ps1` | O que a árvore da UI Automation não expõe: texto que o app desenha (OCR do Windows) e o aspecto de um controle (selo "Em uso", botão desativado) |
| `netmock/` | O app instalado em modo normal contra Meta, Google OAuth e Google Sheets simulados por um `mitmdump` local (opcional, por cenário) |
| `references/<id>/NN.png` | Imagens aceitas, geradas pelo CI (ver [Imagens de referência](#imagens-de-referência)) |

O pytest da suíte rápida **não coleta** esta pasta (`addopts = "--ignore=tests/regression"` no `pyproject.toml`): o motor tem o
próprio ambiente fixado e seus testes rodam no job `Scenarios` da regressão. O `ruff` do CI olha só o pacote `maria_cacau`.

## Adicionar um cenário

1. Escreva `scenarios/mcbdd_<n>.py` com a função `test_*`. Cada `ctx.step` devolve o que leu pela UI Automation, com a chave do
   valor esperado no texto (`orders`, `items`, `product:<nome>`...). Use `app.click(id)` para clicar.
2. Registre o id em `registry.json`: o resumo do job `Scenarios` traz a linha pronta (com o hash) de cada cenário sem teste.
3. Se o texto do cenário nomeia um valor novo, acrescente-o em `vocabulary.json`.
4. Abra o PR de release (ou rode em uma branch `release/X.Y.Z`), espere o `Regression` e rode o workflow **regression-accept** na branch
   de release (Actions → regression-accept → Run workflow) com o id da execução do `Regression`. Ele commita as imagens do
   artefato em `references/` com o bot; revise o diff das imagens no PR.

Cada `ctx.step` devolve o que leu pela UI Automation, com a chave do valor esperado (`orders`, `product:Bombom`...). Um valor
prometido que nenhum passo lê reprova. Os cliques usam `app.click(id)` (é o que desenha o anel no GIF). Um cenário é um arquivo
mais uma linha no `registry.json`:

```python
# scenarios/mcbdd_2.py
from regression_api import scenario
from screens import cards, open_products, query, set_period


@scenario(start='products-empty')   # 'launch' = app recém-aberto; changes_settings=True = reinicia o app depois
def test_query_by_click_updates_cards(ctx):
    start, end = ctx.value('date_start'), ctx.value('date_end')   # vêm do texto do cenário
    ctx.step(lambda a: (open_products(a), set_period(a, start, end))[1])   # um ctx.step por linha Dado/Quando/Então
    ctx.step(query)
    ctx.step(cards)   # o que o passo devolve é comparado com o valor esperado do texto
```

Três coisas além disso, só para quem precisa:

- **Diálogo prometido:** `ctx.step(ação, dialog='Erro DS06')`. A linha promete um diálogo: ele precisa estar aberto na captura e é o
  único permitido (qualquer outro, ou a falta dele, reprova). Os diálogos do app e os do Windows (abrir/salvar arquivo) são filhos da
  janela principal na UI Automation; o motor os enxerga e os fecha ao fim do cenário.
- **Máscara opcional:** `ctx.step(ação, mask_ids=('?meta.order',))`. Um id com `?` só é mascarado quando o controle está na tela (um resultado que
  pode ou não estar aparecendo); sem o `?`, um controle ausente é erro do passo.
- **Ambiente próprio:** `@scenario(start='launch', changes_settings=True, environment=função)`. A função roda logo antes de abrir o
  app e devolve `(variáveis de ambiente do processo, texto da barra de status que indica app pronto)` (ver abaixo, cenários que simulam a rede). O app sempre é aberto de novo.

**Reaproveitar o app aberto:** cenários que começam do mesmo estado declarado (`start='products-empty'`) não reabrem o
app: o motor chama a função de `STATES`. O app reabre quando o cenário pede `launch`, quando o anterior falhou ou
declarou `changes_settings=True`, ou quando o reset falha.

**Evidência:** o artefato `evidencias-<versão>` traz `index.html` e os `<id>.html` (abrem com duplo clique), `results.json`, os GIFs,
as imagens, o `installer.json` e `SHA256SUMS`. O push do bot do `regression-accept` dispara o PR de novo.

> [!NOTE]
> As imagens de `references/` precisam vir de uma execução do CI com a build atual: a janela mudou (Ajuda dentro de
> Configurações, sem barra de menu), então nenhuma referência antiga serve.

## Cenários que simulam a rede

Um cenário com `environment=netmock.prepared(...)` abre o app **sem** `MC_ENVIRONMENT=test`, com a pasta de dados semeada
(`%USERPROFILE%\.mariacacau`: certificado, planilhas, credencial da Meta) e com `HTTPS_PROXY` apontando para um `mitmdump` que responde
como Meta, Google OAuth e Google Sheets e derruba qualquer outro host. Nada sai da máquina; o que a Meta recebeu sai do registro do
simulador (`SIMULATION.meta_events()`). `netmock/requirements.txt` fixa o `mitmproxy` e é instalado só quando o primeiro cenário pede.

`netmock/sheet.json` é a planilha falsa do ambiente de teste; o teste unitário `tests/unit/regression/test_netmock_sheet.py` falha se ela
ficar diferente de `maria_cacau.testing.data`. As datas de 1º pagamento dos pedidos da Meta (91xxx) são deslocadas para hoje a cada
início, então a janela de 7 dias vale em qualquer dia. Pedidos de Produtos e Entregas têm datas fixas de dez/2026 e jan/2027 e as
consultas informam a data, então não dependem de "hoje".

## Imagens de referência

Hoje ficam em `references/` neste repo e entram na branch de release pelo `regression-accept`. **A primeira execução de uma release
precisa que as imagens sejam aceitas:** sem referência, os passos com imagem reprovam, e é isso que pede o `regression-accept`
com o id dessa execução.

O lugar é um só: a variável `REFERENCES_DIR` do motor (função `layout.references`) e o input `references-dir` do workflow; vazio é
`tests/regression/references`. O `regression-accept.yml` lê o mesmo valor na própria variável `REFERENCES_DIR`.

O destino combinado é a wiki deste repo, numa seção própria, pela branch `pr-<n>` da wiki: o `regression-accept` commita as
imagens nessa branch (em vez da branch de release), o PR mostra o diff delas ali e, no merge, a wiki publica a seção. Para
trocar não muda o motor: o `regression.yml` passa a fazer o checkout da wiki e aponta `references-dir` para a pasta da seção, e o
`regression-accept.yml` aponta `REFERENCES_DIR` e o `snapshot-commit` para o mesmo checkout.

## O instalador testado

O `installer.json` da evidência guarda o sha256, a versão, o SHA da head do PR e a **tree** do checkout compilado
(`git rev-parse HEAD^{tree}`): no evento `pull_request` o checkout é o merge de head e base, então só a tree prova o que foi
compilado e permite à `main` conferir que publica o que foi testado.
