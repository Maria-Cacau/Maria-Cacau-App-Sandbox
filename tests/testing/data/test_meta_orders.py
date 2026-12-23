"""`testing/data/_meta_orders.py`: as datas de pagamento da planilha falsa contam a partir de hoje.

Cenário:
- o módulo carregado antes da meia-noite de São Paulo e a planilha lida depois dela: o pedido pago
  "há 7 dias" continua dentro da janela de envio.

Fora deste arquivo: a regra dos 7 dias (backend/.../conversion/test_validation).
"""

import datetime as datetime_module
import importlib.util
from datetime import datetime
from types import ModuleType

import pytest

from maria_cacau_backend.data_source import PaymentCols
from maria_cacau_backend.features.orders.subfeatures.conversion.validation import (
    validate,
)
from maria_cacau_backend.testing.data import HEADER
from maria_cacau_backend.testing.data import _meta_orders as original
from maria_cacau_backend.utils import TIMEZONE
from tests.mocks.clock import frozen_datetime

_BEFORE_MIDNIGHT = datetime(2031, 3, 5, 23, 59, 50, tzinfo=TIMEZONE)
_AFTER_MIDNIGHT = datetime(2031, 3, 6, 0, 0, 10, tzinfo=TIMEZONE)


def _load_at(monkeypatch: pytest.MonkeyPatch, instant: datetime) -> ModuleType:
    """Executa o módulo do zero com o relógio parado em `instant`, como num processo que acabou de abrir."""
    spec = importlib.util.spec_from_file_location(
        "maria_cacau_backend.testing.data._meta_orders_fresh", original.__file__
    )
    module = importlib.util.module_from_spec(spec)
    with monkeypatch.context() as clock:
        clock.setattr(datetime_module, "datetime", frozen_datetime(instant))
        spec.loader.exec_module(module)
    return module


def test_seven_days_old_order_is_still_valid_after_midnight(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A virada do dia não pode empurrar o pedido do 7º dia para fora da janela."""
    # Given
    module = _load_at(monkeypatch, _BEFORE_MIDNIGHT)
    monkeypatch.setattr(module, "datetime", frozen_datetime(_AFTER_MIDNIGHT))

    # When
    rows = {row[0]: dict(zip(HEADER, row, strict=True)) for row in module.meta_rows()}

    # Then
    assert rows[module.NUMBER_LAST_DAY][PaymentCols.DATE.slot(1)] == "27/02/2031"
    validate(rows[module.NUMBER_LAST_DAY], now=_AFTER_MIDNIGHT)
