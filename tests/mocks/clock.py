"""Relógio e datas dos testes: a regra "hoje" é lida dentro dos use cases, sem parâmetro."""

from datetime import date, datetime, timedelta


def frozen_datetime(instant: datetime) -> type[datetime]:
    """Spy de `datetime` cujo `now()` devolve `instant` (com fuso) convertido para o fuso pedido."""

    class FrozenDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return instant.astimezone(tz) if tz else instant.replace(tzinfo=None)

    return FrozenDatetime


def days_ago(today: date, days: int, fmt: str = "%d/%m/%Y") -> str:
    """Data `days` dias antes de `today` (negativo = futuro) no formato da planilha."""
    return (today - timedelta(days=days)).strftime(fmt)
