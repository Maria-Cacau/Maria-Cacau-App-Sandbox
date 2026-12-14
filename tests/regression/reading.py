"""What the UI Automation tree does not expose: text the app paints itself and the look of a control.

The painted lists and the bars of a chart are read with the OCR engine that ships with Windows, from a capture of
the control's own rectangle; the state of a control (a badge, a disabled button) is read from its pixels. Both
return what was seen, and the test compares it with the scenario's text."""

import json
import os
import pathlib
import subprocess
import tempfile

import numpy as np

SCRIPT = pathlib.Path(__file__).with_name('ocr.ps1')
SCALE = 3  # the engine reads small text better when it is enlarged
ROW_TOLERANCE = 0.6  # words whose vertical centres are closer than this fraction of a word's height share a row


def crop(app, rect: list[int]):
    left, top, right, bottom = rect
    return app.grab().crop((left, top, right, bottom))


def ocr_words(image) -> list[dict]:
    """Words of an image with their boxes (in the enlarged image)."""
    big = image.resize((image.width * SCALE, image.height * SCALE))
    with tempfile.TemporaryDirectory() as folder:
        path = pathlib.Path(folder) / 'region.png'
        big.save(path)
        run = subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(SCRIPT), str(path)],
                             capture_output=True, timeout=90, env=dict(os.environ))
    if run.returncode != 0:
        raise RuntimeError(f'OCR failed: {run.stderr.decode("utf-8", "replace")[:300]}')
    text = run.stdout.decode('utf-8-sig').strip()
    return json.loads(text) if text and text != 'null' else []


def ocr_rows(image) -> list[str]:
    """The text of an image, one string per visual row, words from left to right."""
    rows: list[list[dict]] = []
    for word in sorted(ocr_words(image), key=lambda w: w['y'] + w['h'] / 2):
        centre = word['y'] + word['h'] / 2
        if rows and abs(centre - (rows[-1][0]['y'] + rows[-1][0]['h'] / 2)) < word['h'] * ROW_TOLERANCE:
            rows[-1].append(word)
        else:
            rows.append([word])
    return [' '.join(w['text'] for w in sorted(row, key=lambda w: w['x'])) for row in rows]


def read_rows(app, auto_id: str) -> list[str]:
    return ocr_rows(crop(app, app.rect_of(auto_id)))


def read_label_count_rows(app, auto_id: str, label_width: int = 160, count_width: int = 60) -> list[str]:
    """Rows of a chart that draws a label, a bar and a count: the label and count columns are put side by side without the
    bar, so each row reads as "label count"."""
    from PIL import Image
    left, top, right, bottom = app.rect_of(auto_id)
    labels, counts = crop(app, [left, top, left + label_width, bottom]), crop(app, [right - count_width, top, right, bottom])
    joined = Image.new('RGB', (labels.width + 40 + counts.width, labels.height), 'white')
    joined.paste(labels, (0, 0))
    joined.paste(counts, (labels.width + 40, 0))
    return ocr_rows(joined)


def compact(text: str) -> str:
    """Lower-case letters and digits only: OCR is exact on words but may split or drop the dots of a file name."""
    return ''.join(c for c in text.lower() if c.isalnum())


def pixels(app, rect: list[int]) -> np.ndarray:
    return np.asarray(crop(app, rect).convert('RGB')).astype(int)


def has_badge(app, rect: list[int]) -> bool:
    """True when the cell draws a green pill (the "Em uso" mark): many pixels whose green clearly beats red and blue."""
    p = pixels(app, rect)
    return int(((p[..., 1] > p[..., 0] + 10) & (p[..., 1] > p[..., 2] + 10)).sum()) > 200


def text_is_muted(app, rect: list[int]) -> bool:
    """True when the darkest pixel of a button is light grey: the look of a disabled button (an enabled one has dark text)."""
    p = pixels(app, rect)
    luminance = 0.299 * p[..., 0] + 0.587 * p[..., 1] + 0.114 * p[..., 2]
    return float(luminance.min()) > 150
