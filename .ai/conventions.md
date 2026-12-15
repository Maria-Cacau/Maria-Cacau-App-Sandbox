# Convenções

> Convenções específicas deste repositório (como o código é escrito aqui). Para convenções de
> arquitetura do projeto (signals, contratos de camada, DTOs, ErrorModel, strings de UI), ver
> [`Maria-Cacau-Docs/code/conventions.md`](https://github.com/Maria-Cacau/Maria-Cacau-Docs/blob/main/code/conventions.md).

## Imports
Absoluto **entre pacotes**; relativo (`.`/`..`) **dentro do mesmo pacote**. O projeto é instalado
com `pip install -e .`, então `maria_cacau` é sempre resolvível — mas isso não significa usar
absoluto pra tudo. Regra completa e exemplos em
[`Maria-Cacau-Docs/code/conventions.md`](https://github.com/Maria-Cacau/Maria-Cacau-Docs/blob/main/code/conventions.md#imports-internos).

```python
# correto — cruza pra outro pacote (feature → core)
from mc_designsystem.components import DSButton
from maria_cacau.core.error import ErrorModel

# correto — módulos irmãos, mesmo pacote (core/network/_client.py)
from ._request import HTTPRequest

# evitar
from ..core.error import ErrorModel                 # relativo cruzando pra outro pacote
from maria_cacau.core.network._request import HTTPRequest  # absoluto dentro do mesmo pacote
import sys; sys.path.insert(...)                    # gambiarra
```

## Metadados do app
Nunca hardcodar versão, nome do app ou copyright em scripts — ler de `maria_cacau`:

```python
# package.sh
APP_NAME=$(python -c "import maria_cacau; print(maria_cacau.__app_name__)")
VERSION=$(python -c "import maria_cacau; print(maria_cacau.__version__)")
```

## Dependências
- Dependências de runtime → `[project] dependencies` no `pyproject.toml`
- Dependências de build (Nuitka) → `[project.optional-dependencies] build`
- Dependências de dev (isort, pillow) → `[project.optional-dependencies] dev`
- Dependências de teste (pytest, pytest-qt, etc.) → `[project.optional-dependencies] test`
- `requirements.txt` não existe — foi substituído pelo `pyproject.toml`

## Layouts
Usar **layouts Qt** (`QHBoxLayout`, `QVBoxLayout`), nunca `setGeometry` ou posicionamento absoluto.

## Nomenclatura de arquivos
- Snake case: `sheet_normalizer.py`, `use_case.py`
- Features migradas para Clean Arch (`domain/data/presentation`) usam nomes fixos por camada:
  `view.py`, `viewmodel.py`, `controller.py` dentro de `presentation/`; `models.py`, `use_case.py`,
  `signals.py`, `events.py` dentro de `domain/`. Ver estrutura completa em
  [`Maria-Cacau-Docs/architecture/clean-architecture/overview.md`](https://github.com/Maria-Cacau/Maria-Cacau-Docs/blob/main/architecture/clean-architecture/overview.md).

## Nomenclatura Python
- Classes: PascalCase (`DeliveryController`, `GoogleSheetsDataSource`)
- Métodos e funções: snake_case (`set_text`, `get_dates`, `on_ativar`)
- Constantes de módulo: UPPER_SNAKE_CASE (`_SHEET_ID`, `_SCOPES`)
