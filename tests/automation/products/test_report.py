"""Produtos: copiar e salvar o relatório do período.

Cenários:
- MCBDD-14: Copiar coloca o relatório na área de transferência;
- MCBDD-15: Salvar grava o relatório no arquivo escolhido;
- MCBDD-16: cancelar o Salvar não grava nada;
- MCBDD-17: erro ao gravar o arquivo avisa o usuário;
- MCBDD-20: Copiar com o resultado zerado copia o relatório do período.
"""

from collections.abc import Callable
from datetime import date
from pathlib import Path

import pytest
from PyQt6.QtWidgets import QApplication

from tests.support.screens.products import ProductsScreen
from tests.support.system import SaveDialog

_WEEK_REPORT_START = (
    "Entre 07/12/2026 e 13/12/2026 há 3 pedido(s)\n"
    "  30 -> Bombom\n"
    "  25 -> Pirulito\n"
    "  25 -> Trufa\n"
)


@pytest.fixture
def week_result(products: ProductsScreen) -> ProductsScreen:
    products.set_period(date(2026, 12, 7), date(2026, 12, 13))
    products.query()
    return products


class TestProductsReport:
    @pytest.mark.scenario("MCBDD-14")
    def test_copy_puts_report_on_clipboard(
        self, week_result: ProductsScreen, clipboard: QApplication
    ):
        # Given
        clipboard.setText("")

        # When
        week_result.copy()

        # Then
        assert clipboard.text().startswith(_WEEK_REPORT_START)

    @pytest.mark.scenario("MCBDD-15")
    def test_save_writes_report_to_chosen_file(
        self,
        week_result: ProductsScreen,
        clipboard: QApplication,
        save_dialog: SaveDialog,
        tmp_path: Path,
    ):
        # Given
        target = tmp_path / "resumo.txt"
        save_dialog.choose(target)

        # When
        week_result.save()
        week_result.copy()

        # Then
        assert target.read_text(encoding="utf-8") == clipboard.text()
        assert target.read_text(encoding="utf-8").startswith(_WEEK_REPORT_START)

    @pytest.mark.scenario("MCBDD-16")
    def test_cancelled_save_writes_nothing(
        self, week_result: ProductsScreen, save_dialog: SaveDialog, tmp_path: Path
    ):
        # Given
        save_dialog.cancel()

        # When
        week_result.save()

        # Then
        assert list(tmp_path.iterdir()) == []
        assert week_result.grand_total == 80

    @pytest.mark.scenario("MCBDD-17")
    def test_write_failure_warns_the_user(
        self,
        week_result: ProductsScreen,
        save_dialog: SaveDialog,
        expected_dialog: Callable,
        tmp_path: Path,
    ):
        # Given
        save_dialog.choose(tmp_path / "missing" / "resumo.txt")

        # When
        with expected_dialog() as dialog:
            week_result.save()

        # Then
        assert dialog.title == "Erro E001"
        assert week_result.grand_total == 80

    @pytest.mark.scenario("MCBDD-20")
    def test_copy_with_zeroed_result_copies_period_report(
        self, products: ProductsScreen, clipboard: QApplication
    ):
        # Given
        products.set_period(date(2026, 11, 2), date(2026, 11, 8))
        products.query()
        clipboard.setText("")

        # When
        products.copy()

        # Then
        assert clipboard.text().startswith("Entre 02/11/2026 e 08/11/2026 há 0 pedido(s)")
