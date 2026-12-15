"""Gravação da janela para o GIF de evidência: guarda os quadros em PNG e as durações; o GIF é montado pelo cliente."""

import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from PyQt6.QtCore import QObject, QPoint, QRect, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QFontMetrics, QImage, QPainter, QPen

from .protocol import DriverError

MAX_WIDTH = 800
INTERVAL_MS = 100
HOLD_MS = 1000
CLICK_MS = 500
MOVING_CAP_MS = 400
MIN_MS = 40
_BAR_HEIGHT = 30
_RING = 14


class _Frame:
    def __init__(self, file: Path, started: float, hold_ms: int | None) -> None:
        self.file = file
        self.started = started
        self.hold_ms = hold_ms


class Recorder(QObject):
    """Captura a janela de tempos em tempos, só quando ela muda, e nos pontos que o comando marca: o clique
    (com um anel no ponto) e o estado em que o app assentou, que fica `HOLD_MS`. Esperas paradas não geram quadros
    nem tempo no GIF; o movimento (um carregamento) mantém o ritmo real, limitado a `MOVING_CAP_MS` por quadro."""

    def __init__(
        self, grab: Callable[[], QImage], workdir: Path, clock: Callable[[], float] = time.monotonic,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._grab = grab
        self._workdir = workdir
        self._clock = clock
        self._timer = QTimer(self)
        self._timer.setInterval(INTERVAL_MS)
        self._timer.timeout.connect(self.capture)
        self._runs = 0
        self._frames: list[_Frame] = []
        self._raw: QImage | None = None
        self._caption: str | None = None
        self._folder = workdir
        self.target: Path | None = None

    @property
    def active(self) -> bool:
        return self.target is not None

    def start(self, target: Path, caption: str | None) -> None:
        if self.active:
            raise DriverError(f"Já existe uma gravação em {self.target}. Encerre com: record stop.")
        self._runs += 1
        self._folder = self._workdir / f"record-{self._runs}"
        self._folder.mkdir()
        self.target, self._caption, self._frames, self._raw = target, caption, [], None
        self._add(self._grab(), None)
        self._timer.start()

    def caption(self, text: str) -> None:
        self._require_active()
        if self._caption is None:
            raise DriverError("A gravação não tem legenda. Comece com: record start ARQUIVO --caption TEXTO.")
        self._caption = text
        self._add(self._grab(), HOLD_MS)

    def capture(self) -> None:
        """Um quadro novo, se a janela mudou desde o último."""
        image = self._grab()
        if image != self._raw:
            self._add(image, None)

    def click(self, point: QPoint | None) -> None:
        """Quadro com o anel no ponto do clique, antes de a ação rodar."""
        if self.active and point is not None:
            self._add(self._grab(), CLICK_MS, point)

    def settle(self) -> None:
        """O app assentou: o estado que ele mostra fica `HOLD_MS` no GIF."""
        if not self.active:
            return
        image = self._grab()
        if image == self._raw:
            self._frames[-1].hold_ms = HOLD_MS
        else:
            self._add(image, HOLD_MS)

    def stop(self) -> dict[str, Any]:
        """Encerra e devolve o destino e os quadros com a duração de cada um, em milissegundos."""
        self._require_active()
        self.settle()
        self._timer.stop()
        frames = [
            {"file": str(frame.file), "ms": self._duration(index)} for index, frame in enumerate(self._frames)
        ]
        target, self.target = self.target, None
        return {"path": str(target), "frames": frames}

    def _require_active(self) -> None:
        if not self.active:
            raise DriverError("Nenhuma gravação em andamento. Comece com: record start ARQUIVO.")

    def _duration(self, index: int) -> int:
        frame = self._frames[index]
        if frame.hold_ms is not None:
            return frame.hold_ms
        if index + 1 == len(self._frames):
            return HOLD_MS
        elapsed = round((self._frames[index + 1].started - frame.started) * 1000)
        return max(MIN_MS, min(elapsed, MOVING_CAP_MS))

    def _add(self, image: QImage, hold_ms: int | None, point: QPoint | None = None) -> None:
        self._raw = None if point is not None else image
        file = self._folder / f"{len(self._frames):04d}.png"
        if not self._compose(image, point).save(str(file)):
            raise DriverError(f"Não consegui gravar o quadro em {file}.")
        self._frames.append(_Frame(file, self._clock(), hold_ms))

    def _compose(self, image: QImage, point: QPoint | None) -> QImage:
        scale = min(1.0, MAX_WIDTH / image.width())
        frame = image.scaledToWidth(round(image.width() * scale), Qt.TransformationMode.SmoothTransformation)
        bar = _BAR_HEIGHT if self._caption is not None else 0
        canvas = QImage(frame.width(), frame.height() + bar, QImage.Format.Format_RGB32)
        painter = QPainter(canvas)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.drawImage(0, 0, frame)
        if point is not None:
            self._ring(painter, QPoint(round(point.x() * scale), round(point.y() * scale)))
        if bar:
            self._bar(painter, QRect(0, frame.height(), frame.width(), bar))
        painter.end()
        return canvas

    @staticmethod
    def _ring(painter: QPainter, center: QPoint) -> None:
        painter.setBrush(QColor(255, 204, 0, 110))
        painter.setPen(QPen(QColor(220, 30, 30), 3))
        painter.drawEllipse(center, _RING, _RING)

    def _bar(self, painter: QPainter, area: QRect) -> None:
        painter.fillRect(area, QColor(32, 32, 32))
        font = QFont()
        font.setPixelSize(14)
        painter.setFont(font)
        painter.setPen(QColor(255, 255, 255))
        text = QFontMetrics(font).elidedText(self._caption or "", Qt.TextElideMode.ElideRight, area.width() - 16)
        painter.drawText(area, Qt.AlignmentFlag.AlignCenter, text)
