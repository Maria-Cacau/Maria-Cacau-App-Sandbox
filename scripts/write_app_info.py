"""Grava `maria_cacau/assets/app_info.json` com a origem do executável.

Só biblioteca padrão: roda no build antes de qualquer dependência do projeto. Fora do CI
(`GITHUB_REF_NAME` ausente) não grava nada, e o app trata a ausência do arquivo como canal dev.
"""

import json
import os
from datetime import UTC, datetime
from pathlib import Path

TARGET = Path(__file__).resolve().parent.parent / 'maria_cacau' / 'assets' / 'app_info.json'


def main() -> int:
    branch = os.environ.get('GITHUB_REF_NAME')
    if not branch:
        return 0
    info = {
        'branch':   branch,
        'commit':   os.environ.get('GITHUB_SHA', ''),
        'built_at': datetime.now(UTC).isoformat(),
    }
    TARGET.write_text(json.dumps(info, indent=2), encoding='utf-8')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
