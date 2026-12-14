# Regressão da release

A parte do app da [regressão de release](https://github.com/Maria-Cacau/Maria-Cacau-Actions#regressão-do-app-release):
o motor, o grafo e o relatório ficam no `Maria-Cacau-Actions`; aqui fica o que é deste app.

| Caminho | O que é |
|---|---|
| `scenarios/mcbdd_<n>.py` | O teste de um cenário: uma função `test_*` com `@scenario(...)`, um `ctx.step` por linha Dado/Quando/Então |
| `registry.json` | Cenário → função de teste e hash do texto para o qual ele foi escrito |
| `vocabulary.json` | Como o texto nomeia um valor (`counts`, `flags`) e como o relatório o chama (`labels`) |
| `states.py` | Estados de início declarados, com o reset que evita reabrir o app |
| `screens.py` | Leituras e ações da tela de Produtos e o que toda tela usa (abas, copiar, diálogos de arquivo, cliques por posição) |
| `screens_deliveries.py`, `screens_settings.py`, `screens_meta.py`, `screens_opening.py`, `screens_meta_world.py` | O mesmo para Entregas, Configurações, Meta e a abertura do app |
| `reading.py`, `ocr.ps1` | O que a árvore da UI Automation não expõe: texto que o app desenha (OCR do Windows) e o aspecto de um controle (selo "Em uso", botão desativado) |
| `netmock/` | O app instalado em modo normal contra Meta, Google OAuth e Google Sheets simulados por um `mitmdump` local (opcional, por cenário) |
| `references/<id>/NN.png` | Imagens aceitas, geradas pelo CI |

## Adicionar um cenário

1. Escreva `scenarios/mcbdd_<n>.py` com a função `test_*`. Cada `ctx.step` devolve o que leu pela UI Automation, com a chave do
   valor esperado no texto (`orders`, `items`, `product:<nome>`...). Use `app.click(id)` para clicar.
2. Registre o id em `registry.json`: o resumo do job `Scenarios` traz a linha pronta (com o hash) de cada cenário sem teste.
3. Se o texto do cenário nomeia um valor novo, acrescente-o em `vocabulary.json`.
4. Abra o PR de release (ou rode em uma branch `release/X.Y.Z`), espere o `Regression` e rode o workflow **regression-accept** na branch
   de release (Actions → regression-accept → Run workflow) com o id da execução do `Regression`. Ele commita as imagens do
   artefato em `references/` com o bot; revise o diff das imagens no PR.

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
