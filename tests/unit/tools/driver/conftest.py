"""Fixtures do modo de dados reais do driver: uma pasta "real" inventada e as trocas desfeitas ao fim do teste."""

import json
from collections.abc import Iterator
from pathlib import Path

import pytest

from tools.driver.patching import Patches

GOOGLE_CREDENTIAL = json.dumps({"type": "service_account", "client_email": "ficticia@example.com", "private_key": "x"})
META_TOKEN = "token-meta-ficticio"


@pytest.fixture
def real_dir(tmp_path: Path) -> Path:
    """Pasta com o mesmo desenho da pasta de dados do app, só com conteúdo fictício."""
    folder = tmp_path / "real" / ".mariacacau"
    folder.mkdir(parents=True)
    (folder / "google-credentials.credential").write_text(GOOGLE_CREDENTIAL, encoding="utf-8")
    (folder / "meta-access-token.credential").write_text(META_TOKEN, encoding="utf-8")
    (folder / "sheets.json").write_text('[{"nome": "Real", "sheet_id": "abc"}]', encoding="utf-8")
    (folder / "active-sheet.json").write_text('"abc"', encoding="utf-8")
    (folder / "meta-settings.json").write_text('{"dataset_id": "1"}', encoding="utf-8")
    (folder / "storage-index").write_text('{"google-credentials": "file"}', encoding="utf-8")
    (folder / "logs.log").write_text("log real\n", encoding="utf-8")
    return folder


@pytest.fixture
def patches() -> Iterator[Patches]:
    patches = Patches()
    yield patches
    patches.undo()
