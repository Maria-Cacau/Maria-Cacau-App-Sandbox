# Planilha de teste

Preenche planilhas no Google com os pedidos fictícios do app, para testar o app conectado como na loja. Nenhum dado
é de cliente real. Fica aqui por enquanto: o plano é migrar para um lugar próprio de QA.

```bash
python -m tests.sheet fill               # escreve, ou devolve ao estado inicial
python -m tests.sheet check              # diz se alguém mexeu, célula por célula (sai com 1 se mudou)
python -m tests.sheet table              # o que cada pedido testa
python -m tests.sheet certificate ~/c.json  # o arquivo que o app pede em Selecionar certificado; apague depois
```

`fill`, `check` e `table` aceitam o nome de uma planilha; sem ele, valem para todas as de `sheets.json`.

- Rode `fill` no dia do teste: as datas de pagamento da Meta contam a partir de hoje.
- Dois testes ao mesmo tempo na mesma planilha se atrapalham, porque o envio para a Meta grava nela.

## Conta e chave

- A conta de acesso é só de teste, num projeto do Google Cloud separado (`maria-cacau-teste`), e só abre as planilhas
  compartilhadas com ela. **Nunca compartilhe a planilha da loja com essa conta.**
- A chave (JSON em base64) vem da variável `MC_TEST_SHEET_KEY` ou, no Mac, do chaveiro (serviço `kings`, mesmo nome).
  Chave de outro projeto é recusada. Ela nunca fica em arquivo do repositório, card ou log.
- O certificado de teste não leva dados da Meta.

## Criar outra planilha

1. Na conta Google de desenvolvimento, crie a planilha e dê um nome.
2. Compartilhe com a conta de acesso de teste (`client_email` do certificado) como **Editor**, sem notificar. O acesso
   geral fica **Restrito**.
3. Em `sheets.json`, ponha o nome e o id (do endereço, entre `/d/` e `/edit`).
4. Em `orders.py`, diga em `grid` quais pedidos ela tem.
5. `python -m tests.sheet fill "Nome da planilha"`. A aba Cadastro é criada sozinha.

## Refazer a conta de teste

1. No Google Cloud, crie um projeto sem organização e ative a Google Sheets API.
2. Em IAM e admin → Contas de serviço, crie uma conta sem dar papéis.
3. Em Chaves, adicione uma chave JSON, guarde no chaveiro em base64 e apague o arquivo baixado.
4. Com outro nome de projeto, troque `PROJECT` em `access.py`.
