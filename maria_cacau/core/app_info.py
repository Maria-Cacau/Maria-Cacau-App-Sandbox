"""Informações do próprio app em execução: versão, canal e de onde o executável saiu."""

import json
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Final

from maria_cacau import __version__, asset

_STABLE_BRANCH = 'main'
_SHORT_COMMIT = 7


class AppChannel(StrEnum):
    STABLE = 'stable'
    DEV    = 'dev'


@dataclass(frozen=True)
class AppInfo:
    """A dev release compila com a mesma versão do pyproject, então só a branch distingue os canais."""

    version: str
    channel: AppChannel
    branch: str | None
    commit: str | None
    built_at: datetime | None


def _read_app_info() -> AppInfo:
    """Sem `app_info.json` (ou ilegível) o app roda do código-fonte: canal DEV, sem origem conhecida."""
    try:
        with open(asset('app_info.json'), encoding='utf-8') as file:
            raw = json.load(file)
        branch   = str(raw['branch'])
        commit   = str(raw['commit'])[:_SHORT_COMMIT]
        built_at = datetime.fromisoformat(raw['built_at'])
    except (OSError, ValueError, KeyError, TypeError):
        return AppInfo(__version__, AppChannel.DEV, None, None, None)
    channel = AppChannel.STABLE if branch == _STABLE_BRANCH else AppChannel.DEV
    return AppInfo(__version__, channel, branch, commit, built_at)


APP_INFO: Final[AppInfo] = _read_app_info()
