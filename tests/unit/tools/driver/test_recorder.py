"""Gravação da janela: quais quadros entram e quanto cada um dura.

Cenários:
- a espera parada não gera quadro nem tempo: o estado assentado dura 1 s, mesmo depois de muito tempo parado;
- o movimento mantém o ritmo real, e um quadro que ficou parado muito tempo é limitado a 0,4 s;
- o clique gera um quadro com o anel no ponto, por 0,5 s, e o estado que assenta depois vira um quadro novo de 1 s;
- a janela maior que 800 px é reduzida a 800 px de largura;
- a legenda ganha uma barra embaixo e trocar a legenda gera um quadro de 1 s; sem legenda inicial, trocar é erro;
- começar duas vezes, parar sem começar e trocar a legenda sem gravar são erros.
"""

from pathlib import Path

import pytest
from PyQt6.QtCore import QPoint
from PyQt6.QtGui import QColor, QImage

from tools.driver.protocol import DriverError
from tools.driver.recorder import HOLD_MS, Recorder

WHITE, BLUE, GREEN = QColor(255, 255, 255), QColor(0, 0, 255), QColor(0, 160, 0)


class Screen:
    """Janela falsa: a cor atual é o que a gravação vê."""

    def __init__(self, width: int = 400, height: int = 300) -> None:
        self.size = (width, height)
        self.color = WHITE

    def __call__(self) -> QImage:
        image = QImage(*self.size, QImage.Format.Format_RGB32)
        image.fill(self.color)
        return image


class Clock:
    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


@pytest.fixture
def screen() -> Screen:
    return Screen()


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def recorder(qtbot, screen: Screen, clock: Clock, tmp_path: Path) -> Recorder:
    return Recorder(screen, tmp_path, clock)


def durations(result: dict) -> list[int]:
    return [frame["ms"] for frame in result["frames"]]


def nearest(pixel: QColor, *options: QColor) -> QColor:
    """A cor esperada mais próxima: a conferência não depende da rasterização exata."""
    return min(options, key=lambda option: sum(abs(a - b) for a, b in
                                               zip((pixel.red(), pixel.green(), pixel.blue()), (option.red(), option.green(), option.blue()))))


class TestRecorderTiming:
    def test_a_long_still_wait_adds_no_frames_and_the_settled_state_lasts_one_second(
        self, recorder: Recorder, clock: Clock, tmp_path: Path
    ):
        # Given
        recorder.start(tmp_path / "a.gif", None)

        # When
        for _ in range(5):
            clock.advance(30)
            recorder.capture()
        result = recorder.stop()

        # Then
        assert durations(result) == [HOLD_MS]

    def test_movement_keeps_the_real_rhythm_and_a_long_still_frame_is_capped(
        self, recorder: Recorder, screen: Screen, clock: Clock, tmp_path: Path
    ):
        # Given
        recorder.start(tmp_path / "a.gif", None)

        # When
        clock.advance(0.1)
        screen.color = BLUE
        recorder.capture()
        clock.advance(30)
        screen.color = GREEN
        recorder.capture()
        result = recorder.stop()

        # Then
        assert durations(result) == [100, 400, HOLD_MS]

    def test_settling_on_a_new_state_adds_a_frame_that_lasts_one_second(
        self, recorder: Recorder, screen: Screen, tmp_path: Path
    ):
        # Given
        recorder.start(tmp_path / "a.gif", None)
        screen.color = BLUE

        # When
        recorder.settle()
        result = recorder.stop()

        # Then
        assert durations(result) == [40, HOLD_MS]


class TestRecorderFrames:
    def test_click_adds_a_frame_with_a_ring_at_the_point_and_the_next_state_is_a_new_frame(
        self, recorder: Recorder, tmp_path: Path
    ):
        # Given
        recorder.start(tmp_path / "a.gif", None)

        # When
        recorder.click(QPoint(100, 100))
        recorder.settle()
        result = recorder.stop()

        # Then
        ringed = QImage(result["frames"][1]["file"])
        assert durations(result) == [40, 500, HOLD_MS]
        assert nearest(ringed.pixelColor(100 + 14, 100), WHITE, QColor(220, 30, 30)) == QColor(220, 30, 30)
        assert QImage(result["frames"][2]["file"]).pixelColor(114, 100) == WHITE

    def test_window_wider_than_the_limit_is_scaled_down(self, qtbot, clock: Clock, tmp_path: Path):
        # Given
        recorder = Recorder(Screen(1240, 800), tmp_path, clock)

        # When
        recorder.start(tmp_path / "a.gif", None)
        frame = QImage(recorder.stop()["frames"][0]["file"])

        # Then
        assert (frame.width(), frame.height()) == (800, 516)

    def test_caption_adds_a_bar_below_the_window_and_changing_it_adds_a_one_second_frame(
        self, recorder: Recorder, tmp_path: Path
    ):
        # Given
        recorder.start(tmp_path / "a.gif", "Antes")

        # When
        recorder.caption("Depois")
        result = recorder.stop()

        # Then
        frame = QImage(result["frames"][0]["file"])
        assert (frame.width(), frame.height()) == (400, 330)
        assert nearest(frame.pixelColor(2, 2 + 300), WHITE, QColor(32, 32, 32)) == QColor(32, 32, 32)
        assert durations(result) == [40, HOLD_MS]


class TestRecorderErrors:
    def test_start_twice_is_an_error(self, recorder: Recorder, tmp_path: Path):
        # Given
        recorder.start(tmp_path / "a.gif", None)

        # When / Then
        with pytest.raises(DriverError, match="record stop"):
            recorder.start(tmp_path / "b.gif", None)

    def test_stop_and_caption_without_recording_are_errors(self, recorder: Recorder):
        # When / Then
        with pytest.raises(DriverError, match="record start"):
            recorder.stop()
        with pytest.raises(DriverError, match="record start"):
            recorder.caption("x")

    def test_caption_without_an_initial_caption_is_an_error(self, recorder: Recorder, tmp_path: Path):
        # Given
        recorder.start(tmp_path / "a.gif", None)

        # When / Then
        with pytest.raises(DriverError, match="--caption"):
            recorder.caption("x")

    def test_a_second_recording_uses_its_own_folder(self, recorder: Recorder, tmp_path: Path):
        # Given
        recorder.start(tmp_path / "a.gif", None)
        first = recorder.stop()["frames"][0]["file"]

        # When
        recorder.start(tmp_path / "b.gif", None)
        second = recorder.stop()["frames"][0]["file"]

        # Then
        assert Path(first).parent != Path(second).parent
        assert Path(first).exists()
