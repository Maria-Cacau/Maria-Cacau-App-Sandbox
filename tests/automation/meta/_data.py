"""Dados comuns dos testes da Meta."""

from datetime import date, datetime, timedelta

from maria_cacau.assets import strings
from maria_cacau.backend.utils import TIMEZONE
from maria_cacau.testing.data import (NUMBER_COMPLETE, NUMBER_EMAIL_ONLY,
                                      NUMBER_EXPIRED, NUMBER_LAST_DAY,
                                      NUMBER_NO_CONTACT,
                                      NUMBER_NO_PAYMENT_DATE,
                                      NUMBER_PHONE_ONLY, NUMBER_SENT,
                                      NUMBER_ZERO_TOTAL, SENT_AT)
from tests.support.screens.meta import DataField

__all__ = [
    "COMPLETE_DATA", "NUMBER_COMPLETE", "NUMBER_EMAIL_ONLY", "NUMBER_EXPIRED",
    "NUMBER_LAST_DAY", "NUMBER_NO_CONTACT", "NUMBER_NO_PAYMENT_DATE",
    "NUMBER_PHONE_ONLY", "NUMBER_SENT", "NUMBER_ZERO_TOTAL", "SENT_AT",
    "payment_label", "sent_label", "today",
]

COMPLETE_DATA = [
    DataField(strings.DLG_META_CAMPO_TELEFONE, "11 90000-0001", present=True),
    DataField(strings.DLG_META_CAMPO_EMAIL, "cliente1@example.com", present=True),
    DataField(strings.DLG_META_CAMPO_NOME, "", present=True),
    DataField(strings.DLG_META_CAMPO_CEP, "", present=True),
    DataField(strings.DLG_META_CAMPO_CIDADE, "", present=True),
]


def today() -> date:
    return datetime.now(TIMEZONE).date()


def payment_label(days_ago: int) -> str:
    return (today() - timedelta(days=days_ago)).strftime("%d/%m/%y")


def sent_label() -> str:
    return today().strftime("%d/%m/%y")
