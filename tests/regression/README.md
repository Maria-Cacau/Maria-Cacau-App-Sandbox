# Regressão da release

Tudo da [regressão de release](https://github.com/Maria-Cacau/Maria-Cacau-Actions#regressão-do-app-release) está aqui: o motor,
os testes do motor, as frases e os dados de teste. O cenário em si é só o texto dele no Notion. O `Maria-Cacau-Actions` guarda só o workflow que ordena os jobs
(`Scenarios -> Build + Installer -> Regression -> Validate -> Approval -> Result`) e roda o `engine/cli.py` deste checkout.
O workflow chamador é o `.github/workflows/regression.yml`; só um PR de uma branch `release/*` para a `main` faz o trabalho.

| Caminho | O que é |
|---|---|
| `engine/` | O motor: ler os cenários do Notion, dirigir o app, validar, relatório, veredito, aceitar imagens. `engine/tests/` são os testes dele (`python engine/cli.py selftest`, pacotes fixados em `engine/requirements-linux.txt`) |
| `steps/` | O dicionário de frases: um padrão com valores, uma função que age no app ou lê dele. Um módulo por tela (`products.py`, `deliveries.py`, `meta.py`, `settings.py`, `opening.py`), `common.py` para o que vale em mais de uma, `values.py` (os tipos de valor), `worlds.py` (os mundos simulados) e `world.py` (o que a planilha falsa diz) |
| `PHRASES.md` | A lista das frases que o teste entende, escrita do dicionário (`python engine/cli.py phrases`); um teste confere que está em dia |
| `scenes/` | Como chegar em cada tela e ler dela, para as frases usarem: `common.py` (o que toda tela usa e Produtos), `deliveries.py`, `settings.py`, `meta.py` e `meta_world.py` (o que a Meta simulada recebeu), e `reading.py` (o que a árvore da UI Automation não expõe: texto que o app desenha, lido por OCR, e o aspecto de um controle, como o selo "Em uso") |
| `scripts/` | `ocr.ps1`, o OCR do Windows que o `reading.py` chama |
| `netmock/` | O app instalado em modo normal contra Meta, Google OAuth e Google Sheets simulados por um `mitmdump` local (opcional, por frase) |
| `references/<id>/NN.png` | Imagens aceitas, geradas pelo CI (ver [Imagens de referência](#imagens-de-referência)) |

O pytest da suíte rápida **não coleta** esta pasta (`addopts = "--ignore=tests/regression"` no `pyproject.toml`): o motor tem o
próprio ambiente fixado e seus testes rodam no job `Scenarios` da regressão. O `ruff` do CI olha só o pacote `maria_cacau`.

## O cenário é só o texto dele no Notion

Quem define qual cenário existe, está ativo, entra ou sai é o Notion (Essencial e Ativo). O job `Scenarios` lê os textos ao vivo e casa **cada
linha inteira** com uma frase do dicionário; uma linha pode juntar frases conhecidas com " e " ou " e depois " (viram ações do mesmo
passo). Frase desconhecida reprova nesse job, antes de qualquer build, com o cenário, a linha e as 3 frases mais parecidas. Uma linha sob "Cenário" que o motor não leria inteira (recuada sob outra, dentro de uma coluna ou em um bloco sem texto) reprova aí com o cenário, em vez de sumir. Um cenário sem nenhuma linha (o título "Cenário" mudou) ou sem nenhum `Então` também reprova aí: nada nele compara o que o app mostra.
Os cenários de `allowed-missing` que ainda não têm todas as frases só são listados. Não existe arquivo, registro nem hash por cenário.

**Adicionar, editar, desativar ou tirar um cenário feito de frases conhecidas não muda código.** O que um cenário precisa além das
linhas sai das frases: o estado de início (`start=`), o mundo simulado (`world=`), os diálogos prometidos (`dialog=`) e o que
muda sozinho em cada tela (máscaras opcionais do dicionário). Os valores esperados são os valores da frase, lidos do texto.

**Frase nova** = uma função decorada no módulo da tela, com o que ela faz no docstring:

```python
@d.entao('os cards mostram {a:qpedidos}, {b:qitens} e {c:qprodutos}', alias=('vejo {a:qpedidos}, {b:qitens} e {c:qprodutos}',))
def cards_mostram(ctx, a, b, c):
    """Lê os três cards de Produtos."""
    got = cards(ctx.app)
    ctx.check('Pedidos', a, got['orders'])      # o esperado vem do texto; o lido, do app
    ctx.check('Itens a expedir', b, got['items'])
    ctx.check('SKUs únicos', c, got['products'])
```

- `{nome:tipo}` é um valor (os tipos estão em `steps/values.py`), `[trecho]` é opcional (o valor dele vem `None`), `alias=` são outras
  redações que existem nos textos (a canônica é a primeira). Singular e plural (`qpedidos` aceita "1 pedido" e "3 pedidos") e listas de
  qualquer tamanho (`valores`, `itens`, `umade`) são do tipo do valor, não de redações a mais.
- Todo `Dado` e `Então` precisa comparar algo (`ctx.check`); um que não compara reprova no Validate. Um valor da frase que a função
  nunca usa é recusado quando o dicionário é carregado. Um `Dado` que descreve dados confere a planilha falsa (`steps/world.py`), e um
  que descreve o app confere o que o app mostra.
- `ctx.snap(chave)` guarda a tela num momento que o fim do passo não mostra mais, e `ctx.claim(chave, nome)` (numa linha adiante que
  lê esse momento) o transforma na imagem extra `NN-nome.png` do passo. Quem não for pedido é descartado.
- `ctx.mem` guarda o que uma frase leu para outra linha do mesmo cenário.
- Depois de mexer: `python engine/cli.py phrases` reescreve `PHRASES.md`.

Cenário novo: não tem imagem de referência. Abra o PR de release (ou rode em uma branch `release/X.Y.Z`), espere o `Regression` e rode o
workflow **regression-accept** na branch de release (Actions → regression-accept → Run workflow) com o id da execução do `Regression`.
Ele commita as imagens do artefato em `references/<id>/` com o bot, e só aceita uma execução da própria branch de release; revise o diff
das imagens no PR. Um texto editado mantém a comparação com as imagens aceitas. Referência de cenário que saiu do Notion só é listada.

**Reaproveitar o app aberto:** cenários que começam do mesmo estado (`start='products-empty'`) não reabrem o
app: o motor chama a função de `d.states`. O app reabre quando o cenário pede `launch`, quando o anterior falhou ou
rodou num mundo simulado, ou quando o reset falha.

**Evidência:** o artefato `evidencias-<versão>` traz `index.html` e os `<id>.html` (abrem com duplo clique), `results.json`, os GIFs,
as imagens, o `installer.json` e `SHA256SUMS`. O motor também grava, fora dessa pasta, o `evidencias-<versão>.html`: o relatório
inteiro num arquivo só, para o GitHub abrir no navegador quando o workflow o envia sem zip. O push do bot do `regression-accept` dispara o PR de novo.

> [!NOTE]
> As imagens de `references/` precisam vir de uma execução do CI com a build atual: a janela mudou (Ajuda dentro de
> Configurações, sem barra de menu), então nenhuma referência antiga serve.

## Cenários que simulam a rede

Uma frase com `world=` (`steps/worlds.py`, em cima de `netmock.prepared(...)`) abre o app **sem** `MC_ENVIRONMENT=test`, com a pasta de dados semeada
(`%USERPROFILE%\.mariacacau`: certificado, planilhas, credencial da Meta) e com `HTTPS_PROXY` apontando para um `mitmdump` que responde
como Meta, Google OAuth e Google Sheets e derruba qualquer outro host. Nada sai da máquina; o que a Meta recebeu sai do registro do
simulador (`SIMULATION.meta_events()`). `netmock/requirements.txt` fixa o `mitmproxy` e é instalado só quando o primeiro cenário pede.

`netmock/sheet.json` é a planilha falsa do ambiente de teste; o teste unitário `tests/unit/regression/test_netmock_sheet.py` falha se ela
ficar diferente de `maria_cacau_backend.testing.data`. As datas de 1º pagamento dos pedidos da Meta (91xxx) são deslocadas para hoje a cada
início, então a janela de 7 dias vale em qualquer dia. `steps/world.py` lê essa mesma planilha para conferir cada `Dado` e para calcular o que a tela deve mostrar. Pedidos de Produtos e Entregas têm datas fixas de dez/2026 e jan/2027 e as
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
compilado. Hoje nada compara essa tree com a da `main`: o `app-distribution` compila o instalador de novo no merge, então o
arquivo publicado vem de outra build, não do que a regressão testou.
