"""Helpers compartilhados pelas features do app."""

from datetime import datetime, timedelta
from pathlib import Path

from PyQt6.QtWidgets import QFileDialog, QWidget

from maria_cacau.assets import strings

# Formatadores


def format_int(value: int) -> str:
    """Inteiro com separador de milhar brasileiro: 6995 → "6.995"."""
    return f"{value:,}".replace(",", ".")


def format_brl(value: float) -> str:
    """Valor em reais no formato brasileiro: 1234.5 → "R$ 1.234,50"."""
    formatted = f"{value:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return strings.CURRENCY_BRL.format(value=formatted)


_MB = 1_000_000
_GB = 1_000_000_000


def _decimal(value: float) -> str:
    """Uma casa decimal com vírgula: 1.5 → "1,5"."""
    return f"{value:.1f}".replace(".", ",")


def format_size_progress(received: int, total: int) -> str:
    """Progresso de download em unidades decimais: "7,0 de 20,0 MB" ou "612 MB de 1,5 GB"."""
    if total < _GB:
        return strings.UPDATES_SIZE_MB.format(
            received=_decimal(received / _MB), total=_decimal(total / _MB)
        )
    if received < _GB:
        return strings.UPDATES_SIZE_MB_TO_GB.format(
            received=round(received / _MB), total=_decimal(total / _GB)
        )
    return strings.UPDATES_SIZE_GB.format(
        received=_decimal(received / _GB), total=_decimal(total / _GB)
    )


def format_datetime(value: datetime) -> str:
    """Data e hora locais: "12/12/2026, 18:10"."""
    return value.astimezone().strftime("%d/%m/%Y, %H:%M")


def format_relative_datetime(value: datetime, now: datetime | None = None) -> str:
    """Data e hora locais, com "Hoje" e "Ontem" no lugar da data quando for o caso."""
    local = value.astimezone()
    today = (now or datetime.now().astimezone()).astimezone().date()
    time = local.strftime("%H:%M")
    if local.date() == today:
        return strings.UPDATES_TODAY.format(time=time)
    if local.date() == today - timedelta(days=1):
        return strings.UPDATES_YESTERDAY.format(time=time)
    return format_datetime(local)


# Arquivos


def save_text_file(
    parent: QWidget, title: str, default_name: str, file_filter: str, content: str
) -> bool:
    """Pede o destino ao usuário e grava o texto em UTF-8.

    Retorna False se o diálogo for cancelado. Erros de escrita (`OSError`) são propagados.
    """
    path, _ = QFileDialog.getSaveFileName(parent, title, default_name, file_filter)
    if not path:
        return False
    Path(path).write_text(content, encoding="utf-8")
    return True
