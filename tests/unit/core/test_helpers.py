"""`core/helpers.py`: formatadores brasileiros e gravação do texto escolhido pelo usuário.

Cenários:
- inteiro com ponto de milhar, nos limites de 3 e 4 dígitos, zero e negativo;
- valor em reais com duas casas, milhar com ponto e centavos com vírgula;
- texto salvo em UTF-8 no destino escolhido, destino cancelado, erro de escrita propagado;
- título, nome sugerido e filtro repassados ao diálogo;
- progresso de download em MB ou GB conforme o total e o recebido, com uma casa e vírgula;
- data e hora locais no formato brasileiro e "Hoje"/"Ontem" só para esses dois dias, decididos no fuso
  da máquina com valor e agora em outros fusos e com virada de dia.

Fora deste arquivo: o fluxo de copiar/salvar das telas (`shared/report.py`).
"""

import sys
import time
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest
from PyQt6.QtWidgets import QFileDialog

from maria_cacau.core.helpers import (format_brl, format_datetime, format_int,
                                      format_relative_datetime,
                                      format_size_progress, save_text_file)
from tests.support.system import SaveDialog


class TestFormatInt:
    @pytest.mark.parametrize(("value", "expected"), [
        (0, "0"), (7, "7"), (999, "999"), (1000, "1.000"),
        (6995, "6.995"), (1234567, "1.234.567"), (-1234, "-1.234"),
    ])
    def test_thousands_separator(self, value: int, expected: str) -> None:
        """Ponto a cada três dígitos, só quando há mais de três."""
        # Given
        number = value

        # When
        label = format_int(number)

        # Then
        assert label == expected


class TestFormatBrl:
    @pytest.mark.parametrize(("value", "expected"), [
        (0, "R$ 0,00"), (0.99, "R$ 0,99"), (5, "R$ 5,00"), (1234.5, "R$ 1.234,50"),
        (1234567.891, "R$ 1.234.567,89"), (-10.5, "R$ -10,50"),
    ])
    def test_brazilian_currency(self, value: float, expected: str) -> None:
        """Duas casas, vírgula nos centavos e ponto no milhar."""
        # Given
        amount = value

        # When
        label = format_brl(amount)

        # Then
        assert label == expected


class TestSaveTextFile:
    def test_writes_utf8_to_the_chosen_path(self, qapp, save_dialog: SaveDialog, tmp_path: Path) -> None:
        """O texto com acento vai inteiro para o arquivo escolhido e devolve True."""
        # Given
        target = tmp_path / "resumo.txt"
        save_dialog.choose(target)

        # When
        saved = save_text_file(None, "Salvar", "resumo.txt", "Texto (*.txt)", "Sem nenhuma pendência!")

        # Then
        assert saved is True
        assert target.read_bytes() == "Sem nenhuma pendência!".encode()

    def test_cancelled_dialog_writes_nothing(self, qapp, save_dialog: SaveDialog, tmp_path: Path) -> None:
        """Sem destino escolhido nada é gravado e devolve False."""
        # Given
        save_dialog.cancel()

        # When
        saved = save_text_file(None, "Salvar", "resumo.txt", "Texto (*.txt)", "conteúdo")

        # Then
        assert saved is False
        assert list(tmp_path.iterdir()) == []

    def test_write_error_is_propagated(self, qapp, save_dialog: SaveDialog, tmp_path: Path) -> None:
        """Pasta que não existe: o erro de escrita chega a quem chamou."""
        # Given
        save_dialog.choose(tmp_path / "nao-existe" / "resumo.txt")

        # When
        with pytest.raises(OSError):
            save_text_file(None, "Salvar", "resumo.txt", "Texto (*.txt)", "conteúdo")

        # Then
        assert list(tmp_path.iterdir()) == []

    def test_dialog_receives_title_default_name_and_filter(
        self, qapp, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """O diálogo abre com o pai, o título, o nome sugerido e o filtro dados."""
        # Given
        received: list[tuple] = []

        def fake_dialog(*args: object) -> tuple[str, str]:
            received.append(args)
            return "", ""

        monkeypatch.setattr(QFileDialog, "getSaveFileName", fake_dialog)

        # When
        save_text_file(None, "Titulo X", "nome-y.txt", "Filtro Z", "c")

        # Then
        assert received == [(None, "Titulo X", "nome-y.txt", "Filtro Z")]


class TestFormatSizeProgress:
    @pytest.mark.parametrize(("received", "total", "expected"), [
        (7_000_000, 20_000_000, "7,0 de 20,0 MB"),
        (0, 20_000_000, "0,0 de 20,0 MB"),
        (12_345_678, 98_765_432, "12,3 de 98,8 MB"),
        (5_000_000, 999_999_999, "5,0 de 1000,0 MB"),
        (612_000_000, 1_500_000_000, "612 MB de 1,5 GB"),
        (999_999_999, 1_000_000_000, "1000 MB de 1,0 GB"),
        (1_000_000_000, 1_500_000_000, "1,0 de 1,5 GB"),
        (2_345_000_000, 12_000_000_000, "2,3 de 12,0 GB"),
    ])
    def test_unit_follows_total_and_received(self, received: int, total: int, expected: str) -> None:
        """MB até 999 999 999 de total; acima, GB, com o recebido em MB enquanto não chega a 1 GB."""
        # Given
        sizes = (received, total)

        # When
        label = format_size_progress(*sizes)

        # Then
        assert label == expected


class TestFormatDatetime:
    def test_brazilian_day_first_with_local_time(self) -> None:
        """Dia/mês/ano, vírgula e hora de 24 h no fuso local."""
        # Given
        moment = datetime(2026, 3, 5, 18, 10).astimezone()

        # When
        label = format_datetime(moment)

        # Then
        assert label == "05/03/2026, 18:10"

    def test_converts_other_zones_to_local(self) -> None:
        """Um instante em UTC aparece na hora local, não na hora de origem."""
        # Given
        local = datetime(2026, 3, 5, 18, 10).astimezone()
        utc = local.astimezone(UTC)

        # When
        label = format_datetime(utc)

        # Then
        assert label == "05/03/2026, 18:10"


class TestFormatRelativeDatetime:
    _NOW = datetime(2026, 12, 12, 9, 30).astimezone()

    @pytest.mark.parametrize(("value", "expected"), [
        (datetime(2026, 12, 12, 18, 10), "Hoje, 18:10"),
        (datetime(2026, 12, 12, 0, 5), "Hoje, 00:05"),
        (datetime(2026, 12, 11, 23, 59), "Ontem, 23:59"),
        (datetime(2026, 12, 11, 0, 0), "Ontem, 00:00"),
        (datetime(2026, 12, 10, 18, 10), "10/12/2026, 18:10"),
        (datetime(2026, 12, 13, 8, 0), "13/12/2026, 08:00"),
        (datetime(2025, 12, 12, 18, 10), "12/12/2025, 18:10"),
    ])
    def test_today_and_yesterday_replace_the_date(self, value: datetime, expected: str) -> None:
        """Só o dia de hoje e o anterior viram palavra; amanhã e dias antes mostram a data."""
        # Given
        moment = value.astimezone()

        # When
        label = format_relative_datetime(moment, now=self._NOW)

        # Then
        assert label == expected

    def test_yesterday_across_month_boundary(self) -> None:
        """Dia 1 tem como ontem o último dia do mês anterior."""
        # Given
        now = datetime(2026, 3, 1, 8, 0).astimezone()
        moment = datetime(2026, 2, 28, 20, 15).astimezone()

        # When
        label = format_relative_datetime(moment, now=now)

        # Then
        assert label == "Ontem, 20:15"

    def test_without_now_uses_the_clock(self) -> None:
        """Sem `now`, hoje é o dia do relógio."""
        # Given
        moment = datetime.now().astimezone()

        # When
        label = format_relative_datetime(moment)

        # Then
        assert label.startswith("Hoje, ")


@pytest.fixture
def machine_zone(monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    """Fixa o fuso da máquina no do teste e o devolve ao final."""
    if sys.platform == "win32":
        pytest.skip("time.tzset não existe no Windows")

    def use(name: str) -> None:
        monkeypatch.setenv("TZ", name)
        time.tzset()

    yield use
    monkeypatch.undo()
    time.tzset()


class TestZonesDifferentFromTheMachine:
    @pytest.mark.parametrize(("zone", "value", "now", "expected"), [
        ("America/Sao_Paulo", datetime(2026, 12, 11, 23, 30, tzinfo=UTC), datetime(2026, 12, 12, 2, 0, tzinfo=UTC),
         "Hoje, 20:30"),
        ("America/Sao_Paulo", datetime(2026, 12, 12, 1, 0, tzinfo=UTC), datetime(2026, 12, 12, 12, 0, tzinfo=UTC),
         "Ontem, 22:00"),
        ("America/Sao_Paulo", datetime(2026, 12, 10, 12, 0, tzinfo=UTC), datetime(2026, 12, 12, 12, 0, tzinfo=UTC),
         "10/12/2026, 09:00"),
        ("Asia/Tokyo", datetime(2026, 12, 11, 20, 0, tzinfo=UTC), datetime(2026, 12, 12, 1, 0, tzinfo=UTC),
         "Hoje, 05:00"),
        ("Asia/Tokyo", datetime(2026, 12, 11, 12, 0, tzinfo=UTC), datetime(2026, 12, 12, 1, 0, tzinfo=UTC),
         "Ontem, 21:00"),
        ("Asia/Tokyo", datetime(2026, 12, 10, 14, 0, tzinfo=UTC), datetime(2026, 12, 12, 1, 0, tzinfo=UTC),
         "10/12/2026, 23:00"),
    ])
    def test_day_is_decided_in_the_local_zone(self, machine_zone, zone: str, value: datetime, now: datetime,
                                              expected: str) -> None:
        """Hoje e Ontem seguem o dia local, mesmo quando o dia em UTC é outro."""
        # Given
        machine_zone(zone)

        # When
        label = format_relative_datetime(value, now=now)

        # Then
        assert label == expected

    def test_value_and_now_in_other_offsets_are_both_converted(self, machine_zone) -> None:
        """Valor em +05:30 e agora em -08:00 viram o mesmo fuso antes de comparar o dia."""
        # Given
        machine_zone("America/Sao_Paulo")
        value = datetime(2026, 12, 12, 4, 0, tzinfo=timezone(timedelta(hours=5, minutes=30)))
        now = datetime(2026, 12, 11, 20, 0, tzinfo=timezone(timedelta(hours=-8)))

        # When
        label = format_relative_datetime(value, now=now)

        # Then
        assert label == "Ontem, 19:30"

    def test_format_datetime_uses_the_local_zone(self, machine_zone) -> None:
        """O instante em UTC aparece na hora do fuso da máquina."""
        # Given
        machine_zone("Asia/Tokyo")

        # When
        label = format_datetime(datetime(2026, 12, 11, 20, 30, tzinfo=UTC))

        # Then
        assert label == "12/12/2026, 05:30"
