"""Ambiente de execução do app e o diretório de dados que ele usa."""

import atexit
import logging
import os
import shutil
import tempfile
from enum import StrEnum
from pathlib import Path
from typing import Final

_VARIABLE = 'MC_ENVIRONMENT'


class AppEnvironment(StrEnum):
    PROD = 'prod'
    TEST = 'test'


def _resolve_environment() -> AppEnvironment:
    """Valor desconhecido interrompe a abertura: cair em produção por um erro de digitação faria
    um teste usar os dados reais."""
    value = os.environ.get(_VARIABLE, AppEnvironment.PROD)
    try:
        return AppEnvironment(value)
    except ValueError:
        options = ', '.join(AppEnvironment)
        raise ValueError(f'{_VARIABLE}={value!r} é inválido. Use um destes: {options}') from None


ENVIRONMENT: Final[AppEnvironment] = _resolve_environment()


def _discard(path: Path) -> None:
    """Fecha o log antes de apagar: o Windows não remove arquivo aberto."""
    logging.shutdown()
    shutil.rmtree(path, ignore_errors=True)


def _resolve_data_dir() -> Path:
    """No ambiente de teste o diretório é descartável: nenhuma credencial, cache ou log real é lido
    ou gravado, e o que o teste escreve some com o processo."""
    if ENVIRONMENT is not AppEnvironment.TEST:
        return Path.home() / '.mariacacau'
    path = Path(tempfile.mkdtemp(prefix='mariacacau-test-'))
    atexit.register(_discard, path)
    return path


DATA_DIR: Final[Path] = _resolve_data_dir()
