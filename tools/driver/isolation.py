"""Isolamento do processo do app: ambiente, perfil de sandbox e conferência na partida.

A máquina de desenvolvimento tem credenciais reais; o app sobe sempre com HOME descartável, sem
chaveiro, em modo offscreen e, no macOS, dentro do `sandbox-exec`: sem rede IP de saída nos dados
fictícios e, nos reais, com a rede liberada e a pasta real sem escrita."""

import errno
import os
import socket
import sys
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from . import data_mode

KEYRING_BACKEND = "keyring.backends.fail.Keyring"
PLATFORM = "offscreen"
_DROPPED = ("DBUS_SESSION_BUS_ADDRESS", "GOOGLE_APPLICATION_CREDENTIALS", "SSH_AUTH_SOCK", data_mode.REAL_VARIABLE)
_KEYCHAIN_SERVICES = (
    '(deny mach-lookup (global-name "com.apple.SecurityServer")'
    ' (global-name "com.apple.securityd.xpc") (global-name "com.apple.securityd"))'
)
_PROBE_ADDRESS = ("127.0.0.1", 9)


def home_path(session_dir: Path) -> Path:
    return session_dir / "home"


def tmp_path(session_dir: Path) -> Path:
    return session_dir / "tmp"


def canary_path(session_dir: Path) -> Path:
    """Pasta da sessão que o perfil do sandbox proíbe de escrever: serve para provar que o perfil vale."""
    return session_dir / "canary"


def real_homes() -> tuple[Path, ...]:
    """Pastas pessoais reais do usuário: a do ambiente e a do cadastro do sistema, sem repetição."""
    homes = [Path.home()]
    if sys.platform != "win32":
        import pwd
        homes.append(Path(pwd.getpwuid(os.getuid()).pw_dir))
    unique: dict[str, Path] = {}
    for home in homes:
        unique.setdefault(str(home), home)
        unique.setdefault(str(home.resolve()), home.resolve())
    return tuple(unique.values())


def build_environment(base: Mapping[str, str], session_dir: Path, real_dir: Path | None = None) -> dict[str, str]:
    """Ambiente do app: o do usuário sem o que dá acesso a credenciais, com HOME e temporários dentro
    da pasta da sessão e as travas obrigatórias por cima. `real_dir` escolhe os dados reais."""
    environment = {key: value for key, value in base.items() if key not in _DROPPED}
    home, tmp = home_path(session_dir), tmp_path(session_dir)
    environment.update({
        "HOME": str(home),
        "USERPROFILE": str(home),
        "APPDATA": str(home / "AppData" / "Roaming"),
        "LOCALAPPDATA": str(home / "AppData" / "Local"),
        "XDG_CONFIG_HOME": str(home / ".config"),
        "XDG_DATA_HOME": str(home / ".local" / "share"),
        "XDG_CACHE_HOME": str(home / ".cache"),
        "TMPDIR": str(tmp),
        "TEMP": str(tmp),
        "TMP": str(tmp),
        "QT_QPA_PLATFORM": PLATFORM,
        "PYTHON_KEYRING_BACKEND": KEYRING_BACKEND,
        **data_mode.environment(real_dir),
    })
    return environment


def prepare_directories(session_dir: Path) -> None:
    home_path(session_dir).mkdir(exist_ok=True)
    tmp_path(session_dir).mkdir(exist_ok=True)
    canary_path(session_dir).mkdir(exist_ok=True)


def _quote(path: Path) -> str:
    return str(path).replace("\\", "\\\\").replace('"', '\\"')


def _same(first: Path, second: Path) -> bool:
    return first.resolve() == second.resolve()


def _subpaths(paths: Sequence[Path]) -> str:
    return " ".join(f'(subpath "{_quote(path)}")' for path in paths)


def sandbox_profile(homes: Sequence[Path], real_dir: Path | None = None, canary: Path | None = None) -> str:
    """Perfil do `sandbox-exec`: tudo liberado, menos serviços de chaveiro e os chaveiros e a pasta de dados das
    pastas pessoais indicadas. Nos dados fictícios nega também a rede IP de saída. Nos reais a rede fica livre,
    a pasta de dados `real_dir` só perde a escrita (a leitura é o objetivo) e `canary` também perde a escrita."""
    data_dirs = [home / ".mariacacau" for home in homes]
    if real_dir is not None:
        data_dirs = [path for path in data_dirs if not _same(path, real_dir)]
    denied = [*data_dirs, *(home / "Library" / "Keychains" for home in homes)]
    lines = ["(version 1)", "(allow default)"]
    if real_dir is None:
        lines.append("(deny network-outbound (remote ip))")
    lines += [_KEYCHAIN_SERVICES, f"(deny file-read* file-write* {_subpaths(denied)})"]
    if real_dir is not None:
        read_only = [real_dir, *([canary] if canary else [])]
        both = dict.fromkeys(path for original in read_only for path in (original, original.resolve()))
        lines.append(f"(deny file-write* {_subpaths(list(both))})")
    return "\n".join([*lines, ""])


def wrap_command(argv: Sequence[str], profile: Path, platform: str = sys.platform) -> list[str]:
    """No macOS, executa dentro do `sandbox-exec`; nos demais sistemas, o comando como está."""
    if platform == "darwin":
        return ["sandbox-exec", "-f", str(profile), *argv]
    return list(argv)


def sandbox_active(connect: Callable[[tuple[str, int]], None] | None = None) -> bool:
    """Prova que a rede IP de saída está negada tentando abrir uma conexão local: sob o perfil a
    tentativa é recusada pelo sistema (EPERM); sem ele, a porta recusa por outro motivo."""
    def attempt(address: tuple[str, int]) -> None:
        with socket.socket() as probe:
            probe.settimeout(0.5)
            probe.connect(address)

    try:
        (connect or attempt)(_PROBE_ADDRESS)
    except OSError as error:
        return error.errno in (errno.EPERM, errno.EACCES)
    return False


def write_denied(canary: Path) -> bool:
    """Prova que o perfil do sandbox vale neste processo tentando criar um arquivo na pasta que ele proíbe de
    escrever: sob o perfil o sistema recusa (EPERM); sem ele o arquivo nasce e é apagado."""
    probe = canary / "probe"
    try:
        probe.touch(exist_ok=False)
    except OSError as error:
        return error.errno in (errno.EPERM, errno.EACCES)
    probe.unlink()
    return False


def violations(environ: Mapping[str, str], session_dir: Path) -> list[str]:
    """Travas obrigatórias que o ambiente do processo não cumpre."""
    problems = data_mode.violations(environ)
    expected = {
        "QT_QPA_PLATFORM": PLATFORM,
        "PYTHON_KEYRING_BACKEND": KEYRING_BACKEND,
    }
    problems += [f"{name} deve ser {value!r}" for name, value in expected.items() if environ.get(name) != value]
    home = home_path(session_dir)
    if Path(environ.get("HOME", "")).resolve() != home.resolve():
        problems.append(f"HOME deve ser {str(home)!r}")
    return problems
