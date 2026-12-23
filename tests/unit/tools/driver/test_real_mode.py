"""Modo de dados reais do driver: escolha do modo, preparo da pasta real e instalação das travas.

Cenários:
- o modo real roda o app como produção, apontando a pasta real pelo ambiente do processo; o fictício continua igual e
  ignora um valor herdado do ambiente do usuário;
- a conferência da partida reconhece o ambiente do modo real e aponta o que não bate;
- a pasta real precisa existir e ter a credencial do Google em arquivo, e a falta é dita sem tentar o chaveiro;
- instalar as travas troca storages, planilha, Meta e rede, corta tudo que não é Google e esconde o token da Meta; qualquer falha desfaz tudo e impede o app de subir, e a
  pasta de dados do app fora da sessão também impede;
- `open --real` não cria sessão sem credencial em arquivo, grava o modo na sessão e lança o app com o ambiente, o
  perfil de sandbox e a pasta real do modo real; sem a opção nada disso muda;
- o perfil do sandbox do modo real libera a rede, só tira a escrita da pasta real e da pasta de prova, e continua
  negando o chaveiro e as outras pastas de dados; no macOS o sandbox de verdade faz isso e a prova de escrita negada
  reconhece o perfil ativo;
- `open`, `status` e `tree` abrem com o aviso do modo real, e `shot` e `request --save` recusam gravar em repositório git;
  o servidor recusa o `shot` em repositório também.
"""

import json
import subprocess
import sys
import tempfile
from functools import partial
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import requests

from maria_cacau.core.environment import DATA_DIR
from maria_cacau.core.storage import CacheStorage, SecurityStorage, StorageKey
from maria_cacau.core.storage._file import FileStorage
from tests.mocks.driver import DriverWindow, RequestSignals
from tests.mocks.network import RecordingClient
from tools.driver import (
    cli,
    data_mode,
    isolation,
    lifecycle,
    locate,
    output_guard,
    real_meta,
    real_network,
    runner,
    session,
)
from tools.driver.actions import Driver
from tools.driver.network import NetworkCommands
from tools.driver.protocol import Command, DriverError
from tools.driver.traffic import Traffic
from tools.driver.waiting import RequestTracker, Settler

_REPOSITORY_ROOT = Path(lifecycle.__file__).resolve().parents[2]


@pytest.fixture
def temp_root(monkeypatch: pytest.MonkeyPatch):
    root = Path(tempfile.mkdtemp(prefix="t"))
    monkeypatch.setattr(tempfile, "gettempdir", lambda: str(root))
    yield root
    session.remove(root)


def quoted(path: Path) -> str:
    """Caminho como o perfil do sandbox o escreve, com a barra invertida dobrada."""
    return str(path).replace("\\", "\\\\")


class TestDataModeSelection:
    def test_real_mode_runs_as_production_and_points_at_the_real_folder(self, tmp_path: Path):
        # When
        environment = data_mode.environment(tmp_path)

        # Then
        assert environment == {"MC_ENVIRONMENT": "prod", "MC_DRIVER_REAL_DIR": str(tmp_path)}
        assert data_mode.real_dir_of(environment) == tmp_path
        assert data_mode.real_dir_of({"MC_ENVIRONMENT": "test"}) is None

    def test_the_default_real_folder_is_the_apps_data_folder_of_the_user(self):
        # When / Then
        assert data_mode.real_data_dir() == Path.home() / ".mariacacau"

    def test_credential_file_name_is_the_one_the_app_uses(self):
        # Given
        from maria_cacau.core.storage import StorageKey

        # When / Then
        assert data_mode.GOOGLE_CREDENTIAL_FILE == FileStorage._path(SimpleNamespace(_dir=Path()), StorageKey.GOOGLE_CREDENTIALS).name

    def test_process_environment_of_each_mode_has_no_violation(self, tmp_path: Path):
        # When / Then
        assert data_mode.violations(data_mode.environment()) == []
        assert data_mode.violations(data_mode.environment(tmp_path)) == []

    def test_real_variable_with_the_wrong_environment_is_a_violation(self, tmp_path: Path):
        # Given
        environ = {"MC_ENVIRONMENT": "test", "MC_DRIVER_REAL_DIR": str(tmp_path)}

        # When / Then
        assert data_mode.violations(environ) == ["MC_ENVIRONMENT deve ser 'prod'"]

    def test_user_environment_never_selects_the_real_mode_on_its_own(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, temp_root: Path):
        # Given
        base = {"PATH": "/usr/bin", "MC_DRIVER_REAL_DIR": str(tmp_path)}

        # When
        environment = isolation.build_environment(base, temp_root / "sessao")

        # Then
        assert "MC_DRIVER_REAL_DIR" not in environment and environment["MC_ENVIRONMENT"] == "test"


class TestRealFolder:
    def test_a_complete_folder_passes(self, real_dir: Path):
        # When / Then
        data_mode.check_real_folder(real_dir)

    def test_missing_folder_is_reported(self, tmp_path: Path):
        # When / Then
        with pytest.raises(DriverError, match="não existe"):
            data_mode.check_real_folder(tmp_path / "nao-existe")

    def test_credential_outside_a_file_is_reported_without_trying_the_keychain(self, real_dir: Path):
        # Given
        (real_dir / "google-credentials.credential").unlink()

        # When / Then
        with pytest.raises(DriverError, match="não está em arquivo.*não lê o chaveiro"):
            data_mode.check_real_folder(real_dir)


class TestInstallLocks:
    @pytest.fixture
    def session_dir(self) -> Path:
        return DATA_DIR.parent

    def test_all_the_locks_are_installed_and_each_one_holds(self, real_dir: Path, session_dir: Path):
        # When
        patches = data_mode.install_locks(real_dir, session_dir)

        # Then
        try:
            assert patches.missing() == []
            assert FileStorage.save.__name__ == "file_save"
            from maria_cacau_backend.data_source import _google_sheets
            from maria_cacau_backend.features.orders.subfeatures.conversion.meta import (
                MetaRepository,
            )
            assert _google_sheets._SCOPES == ["https://www.googleapis.com/auth/spreadsheets.readonly"]
            assert MetaRepository.send_event.__name__ == "_refuse"
        finally:
            patches.undo()
        assert FileStorage.save.__name__ == "save"

    def test_installed_locks_cut_the_network_to_anything_but_google(self, real_dir: Path, session_dir: Path):
        """A recusa vem da trava, antes de qualquer conexão."""
        # Given
        patches = data_mode.install_locks(real_dir, session_dir)

        # When / Then
        try:
            with pytest.raises(real_network.NetworkRefusedError):
                requests.post("https://graph.facebook.com/v1/events", timeout=1)
        finally:
            patches.undo()

    def test_installed_locks_hide_the_meta_token_and_read_the_rest(self, real_dir: Path, session_dir: Path):
        """O certificado vem da pasta; o token da Meta, que está ao lado, não."""
        # Given
        patches = data_mode.install_locks(real_dir, session_dir)

        # When
        try:
            token = SecurityStorage().retrieve(StorageKey.META_ACCESS_TOKEN)
            credentials = SecurityStorage().retrieve(StorageKey.GOOGLE_CREDENTIALS)
        finally:
            patches.undo()

        # Then
        assert token is None
        assert credentials == (real_dir / "google-credentials.credential").read_text(encoding="utf-8")

    def test_a_lock_undone_by_another_stops_the_app(
        self, real_dir: Path, session_dir: Path, monkeypatch: pytest.MonkeyPatch
    ):
        """Instalar sem erro não basta: no fim, todas precisam continuar valendo."""
        # Given
        original = FileStorage.save
        monkeypatch.setattr(real_network, "install", lambda patches: setattr(FileStorage, "save", original))

        # When
        with pytest.raises(DriverError, match="o app não sobe.*FileStorage.save"):
            data_mode.install_locks(real_dir, session_dir)

        # Then
        assert CacheStorage.save.__name__ == "save"

    def test_without_the_credential_in_a_file_nothing_is_installed(self, real_dir: Path, session_dir: Path):
        # Given
        (real_dir / "google-credentials.credential").unlink()

        # When
        with pytest.raises(DriverError, match="chaveiro"):
            data_mode.install_locks(real_dir, session_dir)

        # Then
        assert FileStorage.save.__name__ == "save"

    def test_a_lock_that_fails_to_install_undoes_the_others_and_stops_the_app(
        self, real_dir: Path, session_dir: Path, monkeypatch: pytest.MonkeyPatch
    ):
        # Given
        def broken(patches):
            raise RuntimeError("o Meta mudou")

        monkeypatch.setattr(real_meta, "install", broken)

        # When
        with pytest.raises(DriverError, match="o app não sobe.*o Meta mudou"):
            data_mode.install_locks(real_dir, session_dir)

        # Then
        assert FileStorage.save.__name__ == "save"

    def test_app_data_folder_outside_the_session_stops_the_app(self, real_dir: Path, tmp_path: Path):
        # When
        with pytest.raises(DriverError, match="fora da sessão"):
            data_mode.install_locks(real_dir, tmp_path / "outra-sessao")

        # Then
        assert FileStorage.save.__name__ == "save"


class TestRealIsolation:
    def test_environment_of_the_real_mode_keeps_every_other_lock(self, real_dir: Path, temp_root: Path):
        # When
        environment = isolation.build_environment({"MC_ENVIRONMENT": "test"}, temp_root / "sessao", real_dir)

        # Then
        assert environment["MC_ENVIRONMENT"] == "prod" and environment["MC_DRIVER_REAL_DIR"] == str(real_dir)
        assert environment["HOME"] == str(temp_root / "sessao" / "home")
        assert environment["QT_QPA_PLATFORM"] == "offscreen"
        assert environment["PYTHON_KEYRING_BACKEND"] == isolation.KEYRING_BACKEND
        assert isolation.violations(environment, temp_root / "sessao") == []

    def test_profile_frees_the_network_and_only_removes_writing_from_the_real_folder_and_the_canary(self, tmp_path: Path):
        # Given
        home, other = tmp_path / "home", tmp_path / "outra"
        real_dir, canary = home / ".mariacacau", tmp_path / "sessao" / "canary"

        # When
        profile = isolation.sandbox_profile([home, other], real_dir, canary)

        # Then
        assert "network-outbound" not in profile
        assert "com.apple.SecurityServer" in profile
        assert f'(subpath "{quoted(home / "Library" / "Keychains")}")' in profile
        assert f'(subpath "{quoted(other / ".mariacacau")}")' in profile
        read_and_write, write_only = [line for line in profile.splitlines() if line.startswith("(deny file-")]
        assert quoted(real_dir) not in read_and_write
        assert write_only.startswith("(deny file-write* ") and "file-read" not in write_only
        assert f'(subpath "{quoted(real_dir)}")' in write_only and f'(subpath "{quoted(canary)}")' in write_only

    def test_profile_of_the_fictional_mode_is_unchanged(self, tmp_path: Path):
        # When
        profile = isolation.sandbox_profile([tmp_path])

        # Then
        assert "(deny network-outbound (remote ip))" in profile
        assert f'(subpath "{quoted(tmp_path / ".mariacacau")}")' in profile
        assert len([line for line in profile.splitlines() if line.startswith("(deny file-")]) == 1

    def test_prepare_directories_creates_the_canary(self, tmp_path: Path):
        # When
        isolation.prepare_directories(tmp_path)

        # Then
        assert isolation.canary_path(tmp_path).is_dir()

    def test_write_proof_without_a_sandbox_is_false_and_leaves_nothing_behind(self, tmp_path: Path):
        # Given
        isolation.prepare_directories(tmp_path)

        # When / Then
        assert isolation.write_denied(isolation.canary_path(tmp_path)) is False
        assert list(isolation.canary_path(tmp_path).iterdir()) == []

    @pytest.mark.parametrize(("error", "denied"), [(1, True), (13, True), (2, False)])
    def test_write_proof_recognises_the_refusal_of_the_system(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, error: int, denied: bool):
        # Given
        def touch(self, *args, **kwargs):
            raise OSError(error, "recusado")

        monkeypatch.setattr(Path, "touch", touch)

        # When / Then
        assert isolation.write_denied(tmp_path) is denied

    @pytest.mark.skipif(sys.platform != "darwin", reason="o sandbox-exec só existe no macOS")
    def test_macos_sandbox_denies_writing_to_the_real_folder_and_the_canary_but_not_reading(self, real_dir: Path, tmp_path: Path):
        # Given
        isolation.prepare_directories(tmp_path)
        canary = isolation.canary_path(tmp_path)
        profile = tmp_path / "perfil.sb"
        profile.write_text(isolation.sandbox_profile([real_dir.parent], real_dir, canary))
        script = (
            "import json, sys\n"
            "from pathlib import Path\n"
            "from tools.driver import isolation\n"
            "real, canary, free = map(Path, sys.argv[1:])\n"
            "def attempt(action):\n"
            "    try:\n        action()\n        return 'ok'\n    except PermissionError:\n        return 'negado'\n"
            "print(json.dumps({\n"
            "  'read': (real / 'sheets.json').read_text(),\n"
            "  'new_file': attempt(lambda: (real / 'novo').write_text('x')),\n"
            "  'overwrite': attempt(lambda: (real / 'sheets.json').write_text('x')),\n"
            "  'delete': attempt(lambda: (real / 'sheets.json').unlink()),\n"
            "  'canary': attempt(lambda: (canary / 'x').write_text('x')),\n"
            "  'free': attempt(lambda: (free / 'x').write_text('x')),\n"
            "  'proof': isolation.write_denied(canary),\n"
            "}))\n"
        )
        free = tmp_path / "livre"
        free.mkdir()
        before = {path.name: path.read_bytes() for path in real_dir.iterdir()}

        # When
        output = subprocess.run(
            ["sandbox-exec", "-f", str(profile), sys.executable, "-c", script, str(real_dir), str(canary), str(free)],
            cwd=_REPOSITORY_ROOT, capture_output=True, text=True, timeout=4, check=True,
        ).stdout

        # Then
        result = json.loads(output)
        assert result == {
            "read": '[{"nome": "Real", "sheet_id": "abc"}]', "new_file": "negado", "overwrite": "negado",
            "delete": "negado", "canary": "negado", "free": "ok", "proof": True,
        }
        assert {path.name: path.read_bytes() for path in real_dir.iterdir()} == before


class TestRealRunnerChecks:
    @pytest.fixture
    def real_environment(self, real_dir: Path, temp_root: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
        directory = temp_root / "sessao"
        monkeypatch.setattr(runner.os, "environ", isolation.build_environment({}, directory, real_dir))
        monkeypatch.setattr(isolation, "write_denied", lambda canary: True)
        monkeypatch.setattr(isolation, "sandbox_active", lambda connect=None: True)
        return directory

    def test_complete_real_environment_passes(self, real_environment: Path):
        # When / Then
        runner._check_isolation(real_environment)

    def test_prod_without_the_real_variable_blocks_the_start(self, real_environment: Path, monkeypatch: pytest.MonkeyPatch):
        # Given
        monkeypatch.delitem(runner.os.environ, "MC_DRIVER_REAL_DIR")

        # When / Then
        with pytest.raises(DriverError, match="MC_ENVIRONMENT"):
            runner._check_isolation(real_environment)

    def test_inactive_sandbox_blocks_the_real_mode_on_macos(self, real_environment: Path, monkeypatch: pytest.MonkeyPatch):
        # Given
        monkeypatch.setattr(runner, "sys", SimpleNamespace(platform="darwin"))
        monkeypatch.setattr(isolation, "write_denied", lambda canary: False)

        # When / Then
        with pytest.raises(DriverError, match="sandbox"):
            runner._check_isolation(real_environment)

    def test_active_sandbox_passes_the_real_mode_on_macos_even_with_the_network_free(self, real_environment: Path, monkeypatch: pytest.MonkeyPatch):
        # Given
        monkeypatch.setattr(runner, "sys", SimpleNamespace(platform="darwin"))
        monkeypatch.setattr(isolation, "sandbox_active", lambda connect=None: False)

        # When / Then
        runner._check_isolation(real_environment)


class TestRealRunnerStart:
    def test_a_lock_that_cannot_be_installed_stops_the_app_before_it_exists(
        self, real_dir: Path, temp_root: Path, monkeypatch: pytest.MonkeyPatch, capsys
    ):
        # Given
        directory = temp_root / "sessao"
        installed: list[tuple[Path, Path]] = []

        def install_locks(real: Path, session_dir: Path):
            installed.append((real, session_dir))
            raise DriverError("Trava do modo real não instalada, o app não sobe: teste")

        class AppCreated:
            instance = staticmethod(lambda: None)

            def __init__(self, *_args):
                raise RuntimeError("o app subiu")

        monkeypatch.setattr(runner.os, "environ", isolation.build_environment({}, directory, real_dir))
        monkeypatch.setattr(runner, "_check_isolation", lambda directory: None)
        monkeypatch.setattr(data_mode, "install_locks", install_locks)
        monkeypatch.setattr("PyQt6.QtWidgets.QApplication", AppCreated)

        # When
        code = runner.main(["--session-dir", str(directory)])

        # Then
        assert code == 2 and installed == [(real_dir, directory)]
        assert "o app não sobe" in capsys.readouterr().err


class _Process:
    pid = 2**22 + 778
    returncode = None

    def poll(self):
        return None


class TestRealLifecycle:
    @pytest.fixture
    def launch(self, temp_root: Path, real_dir: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
        launched: dict[str, Any] = {}

        def popen(argv, **options):
            launched.update(argv=argv, **options)
            return _Process()

        monkeypatch.setattr(subprocess, "Popen", popen)
        monkeypatch.setattr(lifecycle, "call", lambda directory, command, patience, **kw: {"ready": True, "window": [1240, 800]})
        monkeypatch.setattr(session, "pid_alive", lambda pid, *_: True)
        monkeypatch.setattr(session, "runs_session", lambda pid, *_: True)
        monkeypatch.setattr(data_mode, "real_data_dir", lambda: real_dir)
        return launched

    def test_real_open_launches_with_the_real_environment_profile_and_records_the_mode(self, launch: dict, real_dir: Path):
        # When
        lifecycle.open_session("um", timeout=2, real=True)

        # Then
        directory = session.session_dir("um")
        environment = launch["env"]
        assert environment["MC_ENVIRONMENT"] == "prod" and environment["MC_DRIVER_REAL_DIR"] == str(real_dir)
        assert environment["HOME"] == str(directory / "home")
        profile = (directory / "isolation.sb").read_text()
        assert "network-outbound" not in profile and f'(subpath "{quoted(real_dir)}")' in profile
        assert session.read_meta(directory).real is True and lifecycle.is_real("um")

    def test_open_without_the_option_keeps_the_fictional_data_and_ignores_the_users_variable(
        self, launch: dict, real_dir: Path, monkeypatch: pytest.MonkeyPatch
    ):
        # Given
        monkeypatch.setenv("MC_DRIVER_REAL_DIR", str(real_dir))

        # When
        lifecycle.open_session("um", timeout=2)

        # Then
        assert launch["env"]["MC_ENVIRONMENT"] == "test" and "MC_DRIVER_REAL_DIR" not in launch["env"]
        assert "(deny network-outbound (remote ip))" in (session.session_dir("um") / "isolation.sb").read_text()
        assert not lifecycle.is_real("um")

    def test_real_open_without_the_credential_in_a_file_creates_no_session_and_launches_nothing(self, launch: dict, real_dir: Path):
        # Given
        (real_dir / "google-credentials.credential").unlink()

        # When
        with pytest.raises(DriverError, match="chaveiro"):
            lifecycle.open_session("um", timeout=2, real=True)

        # Then
        assert launch == {} and not session.session_dir("um").exists()

    def test_a_session_of_the_fictional_mode_is_not_real(self):
        # When / Then
        assert not lifecycle.is_real("nunca-aberta")


class TestRealCli:
    @pytest.fixture
    def calls(self, monkeypatch: pytest.MonkeyPatch) -> list[Command]:
        calls: list[Command] = []

        def call(directory, command, patience, **arguments):
            calls.append(command)
            return {"elements": [], "number": 1, "method": "GET", "path": "/x", "status": 200, "duration_ms": 1, "size": 2,
                    "replaced": False, "delay": 0.0, "origin": "app", "in_progress": False, "error": None,
                    "request": {"headers": {}, "params": {}, "body": None},
                    "response": {"headers": {}, "body": {"a": 1}, "json": True}}

        monkeypatch.setattr(cli, "call", call)
        return calls

    @pytest.fixture
    def real_session(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(lifecycle, "is_real", lambda name: True)
        monkeypatch.setattr(lifecycle, "state", lambda name: lifecycle.State(name, True, 42, {"window": [1, 2], "pending": 0}))

    def test_open_real_asks_for_the_real_mode_and_starts_with_the_banner(self, monkeypatch: pytest.MonkeyPatch, capsys):
        # Given
        asked: list[bool] = []

        def open_session(name, real=False, app=None):
            asked.append(real)
            return lifecycle.State(name, True, 42, {"window": [1240, 800]})

        monkeypatch.setattr(lifecycle, "open_session", open_session)

        # When
        code = cli.main(["open", "--real"])

        # Then
        assert code == 0 and asked == [True]
        assert capsys.readouterr().out.splitlines()[0] == "DADOS REAIS · só leitura"

    def test_open_real_with_json_says_the_mode(self, monkeypatch: pytest.MonkeyPatch, capsys):
        # Given
        monkeypatch.setattr(lifecycle, "open_session", lambda name, real=False, app=None: lifecycle.State(name, True, 42, {"window": [1, 2]}))

        # When
        cli.main(["open", "--real", "--json"])

        # Then
        assert json.loads(capsys.readouterr().out) == {"window": [1, 2], "data_mode": "real"}

    def test_status_and_tree_start_with_the_banner_in_a_real_session(self, calls: list, real_session, capsys):
        # When
        cli.main(["status"])
        cli.main(["tree"])

        # Then
        lines = capsys.readouterr().out.splitlines()
        assert lines[0] == "DADOS REAIS · só leitura" and "DADOS REAIS · só leitura" in lines[1:]

    def test_a_fictional_session_has_no_banner(self, calls: list, monkeypatch: pytest.MonkeyPatch, capsys):
        # Given
        monkeypatch.setattr(lifecycle, "is_real", lambda name: False)

        # When
        cli.main(["tree"])

        # Then
        assert "DADOS REAIS" not in capsys.readouterr().out

    def test_shot_and_save_inside_a_repository_are_refused_before_asking_the_app(self, calls: list, real_session, tmp_path: Path, capsys):
        # Given
        (tmp_path / ".git").mkdir()

        # When
        shot = cli.main(["shot", str(tmp_path / "print.png")])
        saved = cli.main(["request", "1", "--save", str(tmp_path / "resposta.json")])

        # Then
        assert shot == saved == 1 and calls == []
        assert capsys.readouterr().err.count("repositório git") == 2
        assert not (tmp_path / "resposta.json").exists()

    def test_shot_and_save_inside_the_real_folder_are_refused(self, calls: list, real_session, real_dir: Path, monkeypatch: pytest.MonkeyPatch, capsys):
        # Given
        monkeypatch.setattr(data_mode, "real_data_dir", lambda: real_dir)

        # When
        shot = cli.main(["shot", str(real_dir / "print.png")])
        saved = cli.main(["request", "1", "--save", str(real_dir / "sheets.json")])

        # Then
        assert shot == saved == 1 and calls == []
        assert capsys.readouterr().err.count("pasta de dados reais") == 2
        assert (real_dir / "sheets.json").read_text(encoding="utf-8").startswith("[")

    def test_save_outside_a_repository_works_in_a_real_session(self, calls: list, real_session, tmp_path: Path):
        # When
        code = cli.main(["request", "1", "--save", str(tmp_path / "resposta.json")])

        # Then
        assert code == 0 and json.loads((tmp_path / "resposta.json").read_text()) == {"a": 1}

    def test_a_fictional_session_may_save_inside_a_repository(self, calls: list, monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
        # Given
        (tmp_path / ".git").mkdir()
        monkeypatch.setattr(lifecycle, "is_real", lambda name: False)

        # When
        code = cli.main(["request", "1", "--save", str(tmp_path / "resposta.json")])

        # Then
        assert code == 0 and (tmp_path / "resposta.json").exists()


class TestRealShotInTheApp:
    @pytest.fixture
    def driver(self, qtbot, real_dir: Path) -> Driver:
        window = DriverWindow()
        qtbot.addWidget(window)
        window.show()
        signals = RequestSignals()
        tracker = RequestTracker(signals.started, signals.finished)
        settler = Settler(tracker, locate.modal_dialog, locate.dialog_title)
        traffic = Traffic(RecordingClient(), None, None)
        return Driver(window, tracker, settler, NetworkCommands(traffic), lambda: None, partial(output_guard.refuse_output, real_dir=real_dir))

    def test_the_app_refuses_a_shot_inside_a_repository_even_if_the_client_did_not_ask(self, driver: Driver, tmp_path: Path):
        # Given
        (tmp_path / ".git").mkdir()
        replies: list[dict] = []

        # When
        driver.handle({"command": Command.SHOT.value, "arguments": {"path": str(tmp_path / "print.png")}}, replies.append)

        # Then
        assert replies[-1]["ok"] is False and "repositório git" in replies[-1]["error"]
        assert not (tmp_path / "print.png").exists()

    def test_the_app_refuses_a_shot_inside_the_real_folder(self, driver: Driver, real_dir: Path):
        # Given
        replies: list[dict] = []

        # When
        driver.handle({"command": Command.SHOT.value, "arguments": {"path": str(real_dir / "print.png")}}, replies.append)

        # Then
        assert replies[-1]["ok"] is False and "pasta de dados reais" in replies[-1]["error"]
        assert not (real_dir / "print.png").exists()

    def test_the_app_saves_a_shot_outside_a_repository(self, driver: Driver, tmp_path: Path):
        # Given
        replies: list[dict] = []

        # When
        driver.handle({"command": Command.SHOT.value, "arguments": {"path": str(tmp_path / "print.png")}}, replies.append)

        # Then
        assert replies[-1]["ok"] is True and (tmp_path / "print.png").exists()
