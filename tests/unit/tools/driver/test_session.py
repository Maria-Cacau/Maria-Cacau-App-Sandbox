"""Pasta da sessão do driver: nome, permissão, endereço do socket, metadados e limpeza.

Cenários:
- nome fora do padrão é recusado;
- a pasta nasce só do usuário (onde o sistema tem permissão de arquivo) e criar de novo é erro;
- o endereço do socket cabe no limite do macOS; com diretório temporário longo a raiz muda para `/tmp`;
- metadados gravados voltam iguais, e pasta sem metadados legíveis devolve `None`;
- o pid do próprio processo está vivo e um pid inexistente não;
- só o processo do app desta sessão conta como dela: outro programa com o mesmo número não;
- remover apaga a pasta inteira.
"""

import os
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest

from tools.driver import session
from tools.driver.protocol import DriverError


@pytest.fixture
def temp_root(monkeypatch: pytest.MonkeyPatch):
    """Diretório temporário curto: o caminho do socket tem limite de tamanho no macOS."""
    root = Path(tempfile.mkdtemp(prefix="t"))
    monkeypatch.setattr(tempfile, "gettempdir", lambda: str(root))
    yield root
    session.remove(root)


class TestSession:
    @pytest.mark.parametrize("name", ["", "Maiuscula", "com espaço", "a" * 17, "../fora"])
    def test_invalid_name_is_refused(self, name: str):
        # When / Then
        with pytest.raises(DriverError, match="Nome de sessão inválido"):
            session.validate_name(name)

    def test_directory_is_private_and_cannot_be_created_twice(self, temp_root: Path):
        # When
        directory = session.create("um")

        # Then
        assert directory == temp_root / f"mcdriver-{session._owner()}" / "um"
        if sys.platform != "win32":
            assert stat.S_IMODE(directory.stat().st_mode) == 0o700
            assert stat.S_IMODE(directory.parent.stat().st_mode) == 0o700
        with pytest.raises(DriverError, match="já existe"):
            session.create("um")

    @pytest.mark.skipif(sys.platform == "win32", reason="o Windows usa pipe nomeado, sem limite de caminho")
    def test_long_temp_dir_falls_back_to_tmp(self, monkeypatch: pytest.MonkeyPatch):
        # Given
        monkeypatch.setattr(tempfile, "gettempdir", lambda: "/" + "x" * 90)

        # When
        directory = session.session_dir("default")

        # Then
        assert directory.parent == Path("/tmp") / f"mcdriver-{session._owner()}"
        assert len(session.server_name(directory)) < 104

    def test_server_name_is_a_socket_path_or_a_pipe_name(self, temp_root: Path):
        # When
        name = session.server_name(session.session_dir("um"))

        # Then
        if sys.platform == "win32":
            assert name == f"mcdriver-{session._owner()}-um"
        else:
            assert name.endswith("/um/s.sock") and len(name) < 104

    def test_meta_round_trips_and_missing_meta_is_none(self, temp_root: Path):
        # Given
        directory = session.create("um")
        assert session.read_meta(directory) is None
        meta = session.SessionMeta(pid=4321, server="endereco", started=1.5)

        # When
        session.write_meta(directory, meta)

        # Then
        assert session.read_meta(directory) == meta
        (directory / "session.json").write_text("{quebrado")
        assert session.read_meta(directory) is None

    def test_pid_alive(self):
        # When / Then
        assert session.pid_alive(os.getpid())
        assert not session.pid_alive(2**22 + 12345)

    def test_only_the_runner_of_this_directory_is_the_session(self, temp_root: Path):
        """Um processo vivo que não é o app desta sessão não conta."""
        # Given
        script = "import sys, time; print('ok', flush=True); time.sleep(30)"
        mine, other = temp_root / "mine", temp_root / "other"
        process = subprocess.Popen(
            [sys.executable, "-c", script, "tools.driver.runner", "--session-dir", str(mine)], stdout=subprocess.PIPE,
        )
        process.stdout.readline()

        # When / Then
        try:
            meta = session.SessionMeta(process.pid, "s", time.time())
            assert session.runs_session(meta, mine)
            assert not session.runs_session(session.SessionMeta(os.getpid(), "s", 0.0), mine)
            if sys.platform != "win32":
                assert not session.runs_session(meta, other)
        finally:
            process.kill()
            process.wait()
            process.stdout.close()
        assert not session.runs_session(meta, mine)

    def test_remove_deletes_the_whole_directory(self, temp_root: Path):
        # Given
        directory = session.create("um")
        (directory / "home").mkdir()
        (directory / "home" / "arquivo").write_text("x")

        # When
        session.remove(directory)

        # Then
        assert not directory.exists()
