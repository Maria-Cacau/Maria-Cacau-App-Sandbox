"""`ConversionRepository`: leitura e gravação do pedido na planilha, no contexto do envio.

Cenários:
- `get_by_number`: devolve o pedido encontrado; pedido inexistente levanta `OrderNotFoundError`
  com o número;
- `mark`: grava o status e a data de envio nas colunas `Meta Status` e `Meta Dt Envio`, sem data
  quando ela não é dada; cada status do vocabulário vai com o texto da planilha.
"""

import pytest

from maria_cacau_backend.data_source import SheetCols
from maria_cacau_backend.data_source.errors._errors import OrderNotFoundError
from maria_cacau_backend.features.orders.subfeatures.conversion import (
    repository as repository_module,
)
from maria_cacau_backend.features.orders.subfeatures.conversion.models import (
    SheetStatus,
)
from maria_cacau_backend.features.orders.subfeatures.conversion.repository import (
    ConversionRepository,
)
from tests.mocks.meta import SheetSpy


@pytest.fixture
def sheet(monkeypatch: pytest.MonkeyPatch) -> SheetSpy:
    spy = SheetSpy(
        {
            "26512,1": {SheetCols.ORDER: "26512,1"},
            "26513,0": {SheetCols.ORDER: "26513,0"},
        }
    )
    monkeypatch.setattr(repository_module, "data_source", spy)
    return spy


class TestConversionRepositoryGetByNumber:
    @pytest.mark.parametrize("number", ["26512,1", "26513,0"])
    def test_returns_the_order_of_that_number(
        self, sheet: SheetSpy, number: str
    ) -> None:
        """Devolve o pedido pedido, não outro."""
        # Given / When
        order = ConversionRepository().get_by_number(number)

        # Then
        assert order == {SheetCols.ORDER: number}

    def test_unknown_order_raises_with_the_number(self, sheet: SheetSpy) -> None:
        """Pedido que a planilha não tem vira erro, não `None`."""
        # Given / When / Then
        with pytest.raises(OrderNotFoundError) as raised:
            ConversionRepository().get_by_number("99999,0")
        assert raised.value.number == "99999,0"


class TestConversionRepositoryMark:
    @pytest.mark.parametrize(
        ("status", "text"),
        [
            (SheetStatus.ENVIADO, "Enviado"),
            (SheetStatus.NEGADO, "Negado"),
            (SheetStatus.TESTE, "Teste"),
            (SheetStatus.IGNORADO, "Ignorado"),
        ],
    )
    def test_writes_status_and_date(
        self, sheet: SheetSpy, status: SheetStatus, text: str
    ) -> None:
        """A planilha recebe o texto do status e a data nas duas colunas da Meta."""
        # Given
        repository = ConversionRepository()

        # When
        repository.mark("26512,1", status, "13/12/2026")

        # Then
        assert sheet.updates == [
            ("26512,1", {"meta status": text, "meta dt envio": "13/12/2026"})
        ]

    def test_date_is_empty_by_default(self, sheet: SheetSpy) -> None:
        """`Negado` não leva data de envio: a coluna é limpa."""
        # Given / When
        ConversionRepository().mark("26512,1", SheetStatus.NEGADO)

        # Then
        assert sheet.updates == [
            ("26512,1", {"meta status": "Negado", "meta dt envio": ""})
        ]
