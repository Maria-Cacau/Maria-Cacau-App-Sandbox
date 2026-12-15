"""Entregas: copiar e salvar o relatório do dia.

Cenários:
- MCBDD-39: Copiar coloca o relatório na área de transferência;
- MCBDD-40: Salvar grava o relatório no arquivo escolhido;
- MCBDD-41: cancelar o Salvar não grava nada;
- MCBDD-42: erro ao gravar o arquivo avisa o usuário.
"""

from collections.abc import Callable
from datetime import date
from pathlib import Path

import pytest
from PyQt6.QtWidgets import QApplication

from tests.support.screens.deliveries import DeliveriesScreen
from tests.support.system import SaveDialog


@pytest.fixture
def pendent_day(deliveries: DeliveriesScreen) -> DeliveriesScreen:
    deliveries.set_date(date(2026, 12, 8))
    deliveries.query()
    return deliveries


class TestDeliveriesReport:
    @pytest.mark.scenario("MCBDD-39")
    def test_copy_puts_report_on_clipboard(
        self, pendent_day: DeliveriesScreen, clipboard: QApplication
    ):
        # Given
        clipboard.setText("")

        # When
        pendent_day.copy()

        # Then
        report = clipboard.text()
        assert report.startswith("Para o dia 08/12/26 temos: 2 pedido(s)\n")
        assert "Motoboy = 1" in report
        assert "Correio = 1" in report
        assert "90002,0 -> Cliente Dois | Motoboy | 11 90000-0002" in report

    @pytest.mark.scenario("MCBDD-40")
    def test_save_writes_report_to_chosen_file(
        self,
        pendent_day: DeliveriesScreen,
        clipboard: QApplication,
        save_dialog: SaveDialog,
        tmp_path: Path,
    ):
        # Given
        target = tmp_path / "entregas.txt"
        save_dialog.choose(target)

        # When
        pendent_day.save()
        pendent_day.copy()

        # Then
        assert target.read_text(encoding="utf-8") == clipboard.text()
        assert clipboard.text().startswith("Para o dia 08/12/26")

    @pytest.mark.scenario("MCBDD-41")
    def test_cancelled_save_writes_nothing(
        self, pendent_day: DeliveriesScreen, save_dialog: SaveDialog, tmp_path: Path
    ):
        # Given
        save_dialog.cancel()

        # When
        pendent_day.save()

        # Then
        assert list(tmp_path.iterdir()) == []
        assert pendent_day.total_count == "2"

    @pytest.mark.scenario("MCBDD-42")
    def test_write_failure_warns_the_user(
        self,
        pendent_day: DeliveriesScreen,
        save_dialog: SaveDialog,
        expected_dialog: Callable,
        tmp_path: Path,
    ):
        # Given
        save_dialog.choose(tmp_path / "missing" / "entregas.txt")

        # When
        with expected_dialog() as dialog:
            pendent_day.save()

        # Then
        assert dialog.title == "Erro E001"
        assert pendent_day.total_count == "2"
