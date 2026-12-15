"""Log do app (`observability.log`): formato da linha e destino.

Cenários:
- evento sem dados: só o nome; com dados: texto entre aspas, número e booleano sem;
- ordem dos dados preservada;
- o destino é o arquivo `logs.log` da pasta de dados e o evento chega nele;
- criar outra instância não duplica o destino do log (cada evento sai uma vez).

Fora deste arquivo: quais eventos cada módulo emite (`test_client.py`, `test_server.py`).
"""

import logging
from enum import Enum
from pathlib import Path

import pytest

from maria_cacau.core.environment import DATA_DIR
from maria_cacau.core.observability import (AppEvent, _Observability,
                                            observability)


class Event(Enum):
    SAMPLE = "SAMPLE"


class TestObservabilityFormat:
    def test_event_without_data_is_only_its_name(self, caplog: pytest.LogCaptureFixture) -> None:
        """Sem dados, a linha é só o nome do evento."""
        # Given / When
        with caplog.at_level(logging.INFO, logger="maria_cacau"):
            observability.log(AppEvent.APP_START)

        # Then
        assert caplog.messages == ["APP_START"]

    def test_strings_are_quoted_and_other_values_are_not(self, caplog: pytest.LogCaptureFixture) -> None:
        """Texto vai entre aspas; número e booleano, crus; a ordem dos dados é mantida."""
        # Given / When
        with caplog.at_level(logging.INFO, logger="maria_cacau"):
            observability.log(Event.SAMPLE, where="x y", count=3, ratio=0.5, ok=True)

        # Then
        assert caplog.messages == ['SAMPLE  where="x y"  count=3  ratio=0.5  ok=True']

    def test_new_instance_does_not_duplicate_handlers(self) -> None:
        """Instanciar de novo reaproveita o destino já ligado ao logger."""
        # Given
        before = list(logging.getLogger("maria_cacau").handlers)

        # When
        _Observability()

        # Then
        assert logging.getLogger("maria_cacau").handlers == before

    def test_event_reaches_log_file_in_data_dir(self) -> None:
        """O destino é `logs.log` na pasta de dados e o evento é gravado lá."""
        # Given
        handlers = [h for h in logging.getLogger("maria_cacau").handlers if isinstance(h, logging.FileHandler)]

        # When
        observability.log(Event.SAMPLE, marker="arquivo-12345")
        for handler in handlers:
            handler.flush()

        # Then
        assert [Path(h.baseFilename) for h in handlers] == [DATA_DIR / "logs.log"]
        assert 'SAMPLE  marker="arquivo-12345"' in (DATA_DIR / "logs.log").read_text(encoding="utf-8")
