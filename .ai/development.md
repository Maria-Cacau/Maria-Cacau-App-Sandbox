# Desenvolvimento

## Setup inicial

**macOS / Git Bash:**
```bash
./scripts/build.sh
```
Detecta macOS ou Windows e:
1. Instala `direnv` (macOS via Homebrew)
2. Cria o venv (`venv/`)
3. Instala o pacote e dependências via `pip install -e .`
4. Libera o direnv com `direnv allow`

Após o setup, abrir um novo terminal na pasta já ativa o venv automaticamente.

**Windows (CMD / PowerShell):**
```bat
scripts\build.bat
```
Faz o mesmo sem direnv — o VS Code detecta o venv automaticamente.

## Rodar o app
```bash
python -m maria_cacau
```

## Ambiente de teste
```bash
MC_ENVIRONMENT=test python -m maria_cacau
```
Abre o app completo, já autenticado e com a planilha "Planilha de teste", sem rede, sem Keychain
real e sem ler nem gravar `~/.mariacacau` (o diretório de dados vira uma pasta temporária). A
planilha é falsa e fixa, com pedidos em dezembro de 2026: nos filtros de data, usar 07/12/2026 a
13/12/2026 (3 pedidos, 80 itens, 3 produtos) ou o dia 08/12/2026 para entregas e pagamento
pendente. Também: 08/12/2026 a 15/12/2026 (3 pedidos, 62 itens, 4 produtos). Os demais casos
ficam em semanas próprias, para não mexer nesses totais: 21/12/2026 (Outro Espec. "5 Trufa // 3
Pirulito"), 28 e 29/12/2026 (Brownie e brownie), 04 e 05/01/2027 (Pirulito e Pirulitos), 11/01/2027 (Entregas: 5 pedidos, 2 Retirada, 1 Motoboy e 2 Sedex; pendentes de R$ 80,00 e R$ 0,01, e um pedido pago R$ 20,00 a mais). Tudo o que
o app grava (planilha, credenciais, cache, log) é descartado ao fechar. Sem a
variável, o comportamento é o de sempre.

## Rodar os testes
```bash
pip install -e ".[test]"
pytest
QT_QPA_PLATFORM=offscreen pytest   # sem abrir janelas
```

Pastas de `tests/` (`unit/`, `automation/`, `smoke/`, `mocks/`, `support/`, `regression/`), regras dos testes de tela
(marcador de cenário, `expected_dialog`, `sheet_fault`) e o mínimo de cobertura:
[`Maria-Cacau-Docs/code/testing.md`](https://github.com/Maria-Cacau/Maria-Cacau-Docs/blob/main/code/testing.md).
A regressão da release (`tests/regression/`) fica fora do `pytest` comum: ver o `README.md` dela.

## Instalar dependências de build
```bash
scripts/build.sh build   # ou scripts\build.bat build no Windows
```

## Gerar executável
Automatizado via CI (workflow `app-distribution`) — ver [`packaging.md`](./packaging.md). Não é
mais gerado localmente.

## Adicionar dependência
1. Adicionar em `pyproject.toml` no grupo correto
2. Rodar `pip install -e .` (ou `pip install -e ".[build]"` para deps de build)

## Atualizar versão
Feito automaticamente pelo workflow `pr-release` ao escolher o tipo de bump (`major`/`minor`/`patch`)
— não editar `pyproject.toml` manualmente pra isso.

## Assets
Imagens ficam em `maria_cacau/assets/images/`. Caminhos são relativos à raiz do projeto (de onde `python -m maria_cacau` é executado).

## Google Sheets — configuração inicial
Na primeira vez, o app precisa do `.json` da Service Account para autenticar.

1. Na sidebar, **Configurações** → seção **Segurança** → **Selecionar certificado** → escolher o `.json` da Service
   Account
2. Em **Configurações** → seção **Planilhas** → **Conectar planilha** → colar o link da planilha e dar um nome

As credenciais são salvas via `SecurityStorage`: no cofre do sistema (Keychain no macOS, Credential
Manager no Windows) quando o dado cabe, ou em arquivo protegido por permissões em `~/.mariacacau/`
quando não cabe ou o cofre está indisponível na máquina — o `google-credentials` (JSON da service
account) sempre cai em arquivo, por ser grande demais para o cofre. Nas próximas execuções, o app
autentica automaticamente e as planilhas já conectadas aparecem em **Configurações** → **Planilhas**, onde
**Usar** troca a planilha ativa.

Lista de planilhas salvas: `~/.mariacacau/sheets.json`

### Credencial da Meta (envio de conversões)
A credencial da Meta vem **no mesmo `.json`** da Service Account, num bloco opcional do app, importado
pelo mesmo botão **Selecionar certificado** (Configurações → Segurança):

```json
{
  "type": "service_account",
  "...": "demais campos do Google",
  "maria_cacau": {
    "meta": { "access_token": "...", "dataset_id": "...", "test_event_code": "opcional" }
  }
}
```

O app tira o bloco antes de salvar a credencial do Google e grava o token no `SecurityStorage`
(`meta-access-token`) e o resto no `CacheStorage` (`~/.mariacacau/meta-settings.json`). Sem o bloco,
o import funciona como antes. Com `test_event_code`, todo envio vai para a área de teste da Meta e a
planilha grava `Teste` — **o arquivo distribuído para uso real não leva esse campo**. O arquivo tem o
token de produção e a chave do Google: nunca versionar.

Envio: item **Meta** da sidebar (grupo Integrações): digitar o número do pedido, **Buscar** e enviar.

### Escopo de leitura e escrita
O client do Sheets é criado em `backend/data_source/_google_sheets.py`, com escopo de leitura e
escrita desde 14/09/2026 (era só leitura antes disso):

```python
_SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]

creds = Credentials.from_service_account_info(credentials, scopes=_SCOPES)
```

Dar permissão à Service Account no compartilhamento da planilha não basta sozinho: o escopo é
pedido na autenticação, e é ele que decide o que o client pode fazer — a permissão do
compartilhamento é a identidade, o escopo é o poder. Escrita disponível via `update_order`, com
allowlist de colunas (`WRITABLE_COLS`) — arquitetura completa em
[`Maria-Cacau-Docs/backend/overview.md`](https://github.com/Maria-Cacau/Maria-Cacau-Docs/blob/main/backend/overview.md),
seção "Escrita — `update_order`".
