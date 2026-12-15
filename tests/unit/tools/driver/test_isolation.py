"""Isolamento do processo do app: ambiente, perfil de sandbox e conferência na partida.

Cenários:
- o ambiente tem HOME e temporários dentro da sessão, offscreen, chaveiro que falha e ambiente de teste, por cima do
  ambiente do usuário, sem as variáveis que dão acesso a credenciais;
- o perfil do `sandbox-exec` nega rede IP, serviços de chaveiro e os caminhos reais indicados, com aspas escapadas;
- o comando só é envolvido pelo `sandbox-exec` no macOS;
- a prova de rede negada reconhece a recusa do sistema e não confunde com porta fechada nem conexão aberta;
- a conferência da partida lista cada trava que o ambiente do processo não cumpre.
"""

import errno
from pathlib import Path, PurePosixPath

import pytest

from tools.driver import isolation

_REAL_HOME = PurePosixPath("/Users/pessoa")


@pytest.fixture
def session_dir(tmp_path: Path) -> Path:
    return tmp_path / "sessao"


class TestIsolationEnvironment:
    def test_environment_is_locked_inside_the_session(self, session_dir: Path):
        # Given
        base = {
            "PATH": "/usr/bin", "HOME": str(_REAL_HOME), "MC_ENVIRONMENT": "prod",
            "QT_QPA_PLATFORM": "cocoa", "DBUS_SESSION_BUS_ADDRESS": "x", "SSH_AUTH_SOCK": "y",
            "GOOGLE_APPLICATION_CREDENTIALS": "z",
        }

        # When
        environment = isolation.build_environment(base, session_dir)

        # Then
        assert environment["PATH"] == "/usr/bin"
        assert environment["HOME"] == str(session_dir / "home")
        assert environment["USERPROFILE"] == str(session_dir / "home")
        assert environment["TMPDIR"] == environment["TEMP"] == environment["TMP"] == str(session_dir / "tmp")
        assert environment["MC_ENVIRONMENT"] == "test"
        assert environment["QT_QPA_PLATFORM"] == "offscreen"
        assert environment["PYTHON_KEYRING_BACKEND"] == "keyring.backends.fail.Keyring"
        assert not {"DBUS_SESSION_BUS_ADDRESS", "SSH_AUTH_SOCK", "GOOGLE_APPLICATION_CREDENTIALS"} & set(environment)
        assert base["HOME"] == str(_REAL_HOME)

    def test_directories_are_created_inside_the_session(self, session_dir: Path):
        # Given
        session_dir.mkdir()

        # When
        isolation.prepare_directories(session_dir)

        # Then
        assert (session_dir / "home").is_dir() and (session_dir / "tmp").is_dir()


class TestIsolationSandbox:
    def test_profile_denies_network_keychain_and_real_paths(self):
        # When
        profile = isolation.sandbox_profile([_REAL_HOME, PurePosixPath("/Users/outra")])

        # Then
        assert "(deny network-outbound (remote ip))" in profile
        assert "com.apple.SecurityServer" in profile and "com.apple.securityd" in profile
        for home in (_REAL_HOME, PurePosixPath("/Users/outra")):
            assert f'(subpath "{home / ".mariacacau"}")' in profile
            assert f'(subpath "{home / "Library" / "Keychains"}")' in profile

    def test_profile_escapes_quotes_in_paths(self):
        # When
        profile = isolation.sandbox_profile([PurePosixPath('/Users/a"b')])

        # Then
        assert 'a\\"b' in profile

    def test_real_homes_has_no_repetition(self):
        # When
        homes = isolation.real_homes()

        # Then
        assert homes and len(set(homes)) == len(homes)

    @pytest.mark.parametrize(("platform", "wrapped"), [("darwin", True), ("win32", False), ("linux", False)])
    def test_only_macos_runs_inside_sandbox_exec(self, platform: str, wrapped: bool):
        # When
        command = isolation.wrap_command(["python", "-m", "x"], PurePosixPath("/p/perfil.sb"), platform)

        # Then
        expected = ["sandbox-exec", "-f", "/p/perfil.sb", "python", "-m", "x"] if wrapped else ["python", "-m", "x"]
        assert command == expected

    @pytest.mark.parametrize(
        ("error", "active"),
        [(errno.EPERM, True), (errno.EACCES, True), (errno.ECONNREFUSED, False), (None, False)],
    )
    def test_probe_tells_a_denied_network_from_a_closed_port(self, error: int | None, active: bool):
        # Given
        def connect(address: tuple[str, int]) -> None:
            if error is not None:
                raise OSError(error, "recusado")

        # When / Then
        assert isolation.sandbox_active(connect) is active


class TestIsolationViolations:
    def _environ(self, session_dir: Path) -> dict[str, str]:
        return isolation.build_environment({}, session_dir)

    def test_complete_environment_has_no_violation(self, session_dir: Path):
        # When / Then
        assert isolation.violations(self._environ(session_dir), session_dir) == []

    @pytest.mark.parametrize("name", ["MC_ENVIRONMENT", "QT_QPA_PLATFORM", "PYTHON_KEYRING_BACKEND", "HOME"])
    def test_each_missing_lock_is_reported(self, session_dir: Path, name: str):
        # Given
        environ = self._environ(session_dir)
        environ[name] = str(_REAL_HOME) if name == "HOME" else "outro"

        # When
        problems = isolation.violations(environ, session_dir)

        # Then
        assert len(problems) == 1 and problems[0].startswith(name)
