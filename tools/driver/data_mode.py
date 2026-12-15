"""Origem dos dados do app no driver: único ponto que decide de onde eles vêm.

Dois modos, fixos por sessão: dados fictícios do ambiente de teste (padrão) ou, com `open --real`, os dados
reais da máquina, só para leitura. No modo real o app roda como em produção, mas por cima de uma pasta que ele
só lê e de travas instaladas aqui antes de ele existir."""

from collections.abc import Mapping
from pathlib import Path

from .patching import Patches
from .protocol import DriverError

REAL_VARIABLE = "MC_DRIVER_REAL_DIR"
REAL_BANNER = "DADOS REAIS · só leitura"
GOOGLE_CREDENTIAL_FILE = "google-credentials.credential"


def real_data_dir() -> Path:
    """Pasta de dados que o app em produção usa nesta máquina."""
    return Path.home() / ".mariacacau"


def environment(real_dir: Path | None = None) -> dict[str, str]:
    """Variáveis de ambiente que escolhem a origem dos dados."""
    if real_dir is None:
        return {"MC_ENVIRONMENT": "test"}
    return {"MC_ENVIRONMENT": "prod", REAL_VARIABLE: str(real_dir)}


def real_dir_of(environ: Mapping[str, str]) -> Path | None:
    """Pasta real do ambiente de um processo, ou `None` no modo fictício."""
    value = environ.get(REAL_VARIABLE)
    return Path(value) if value else None


def violations(environ: Mapping[str, str]) -> list[str]:
    """O que, no ambiente do processo, não corresponde à origem dos dados escolhida."""
    expected = environment(real_dir_of(environ) or None)
    return [
        f"{name} deve ser {value!r}"
        for name, value in expected.items()
        if name != REAL_VARIABLE and environ.get(name) != value
    ]


def check_real_folder(real_dir: Path) -> None:
    """A pasta real precisa existir e ter a credencial do Google em arquivo: o chaveiro não é lido."""
    if not real_dir.is_dir():
        raise DriverError(f"A pasta de dados reais {real_dir} não existe. Abra o app normal e conecte o certificado antes.")
    if not (real_dir / GOOGLE_CREDENTIAL_FILE).is_file():
        raise DriverError(
            f"A credencial do Google não está em arquivo em {real_dir}, e o modo real não lê o chaveiro. "
            "Reconecte o certificado no app normal para que ela fique em arquivo."
        )


def install_locks(real_dir: Path, session_dir: Path) -> Patches:
    """Instala as travas do modo real antes de o app existir; se qualquer uma falhar, levanta `DriverError`
    e o app não sobe."""
    check_real_folder(real_dir)
    patches = Patches()
    try:
        from maria_cacau.core.environment import DATA_DIR

        from . import real_meta, real_network, real_sheets, real_storage
        from .overlay import Overlay

        if session_dir.resolve() not in DATA_DIR.resolve().parents:
            raise DriverError(f"a pasta de dados do app ({DATA_DIR}) está fora da sessão")
        real_storage.install(patches, Overlay(real_dir, real_storage.HIDDEN_FILES))
        real_sheets.install(patches)
        real_meta.install(patches)
        real_network.install(patches)
        if patches.missing():
            raise DriverError(", ".join(patches.missing()))
    except Exception as error:
        patches.undo()
        raise DriverError(f"Trava do modo real não instalada, o app não sobe: {error}") from error
    return patches


def prepare_data() -> None:
    """Completa os dados fictícios que o app não semeia sozinho ao abrir: as credenciais da Meta."""
    from maria_cacau.testing import seed_meta_credentials

    seed_meta_credentials()
