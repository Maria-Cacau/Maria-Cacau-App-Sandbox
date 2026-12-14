"""Prepara o código real do app para o teste de atualização, sem rede externa e sem chave real.

Muda só o necessário: a versão, o endereço das releases, a chave pública e o clique no pop-up."""

import pathlib
import re
import sys

APP, VERSION, PUBLIC_KEY = pathlib.Path(sys.argv[1]), sys.argv[2], sys.argv[3]
SERVER = 'http://127.0.0.1:8765'


def edit(path: str, *changes: tuple[str, str]) -> None:
    file = APP / path
    text = file.read_text(encoding='utf-8')
    for pattern, new in changes:
        text, count = re.subn(pattern, lambda _m, new=new: new, text, flags=re.S | re.M)
        assert count == 1, f'{path}: {pattern!r} casou {count} vezes'
    file.write_text(text, encoding='utf-8', newline='')


edit('pyproject.toml', (r'^version = "[^"]+"', f'version = "{VERSION}"'))
edit('maria_cacau/features/updates/constants.py',
     (r"^MANIFEST_URL: Final\s*= '[^']+'", f"MANIFEST_URL: Final = '{SERVER}/latest.json'"),
     (r"^ASSET_URL_PREFIX: Final\s*= '[^']+'", f"ASSET_URL_PREFIX: Final = '{SERVER}/'"),
     (r"^PUBLIC_KEYS: Final = \(.*?^\)", f"PUBLIC_KEYS: Final = ('{PUBLIC_KEY}',)"))
# O canal vem da branch do build; aqui simula a main.
edit('scripts/write_app_info.py', (r"os\.environ\.get\('GITHUB_REF_NAME'\)", "'main'"))
# O pop-up aparece de verdade e, depois de 6 s (tempo do print), alguém clica no primeiro botão.
edit('maria_cacau/features/updates/presentation/controller.py',
     (r"^        chosen = dialog\.exec\(\)", "        QTimer.singleShot(6000, dialog.buttons[0].click)\n        chosen = dialog.exec()"))
print('app preparado:', VERSION)
