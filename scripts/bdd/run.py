"""Installs the real app and drives it from outside through UI Automation (discovery step)."""

import json
import os
import pathlib
import subprocess
import sys
import time

from pywinauto import Application, Desktop

INSTALLER, OUT = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)
NAME = 'MC Consultas'
EXE = pathlib.Path(os.environ['LOCALAPPDATA']) / 'Programs' / NAME / f'{NAME}.exe'


def dump(window) -> list[dict]:
    rows = []
    for item in window.descendants():
        info = item.element_info
        rows.append({'type': info.control_type, 'name': info.name, 'id': info.automation_id,
                     'class': info.class_name, 'rect': str(info.rectangle)})
    return rows


code = subprocess.run([str(INSTALLER), '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART'], timeout=300).returncode
print('install', code, EXE.is_file(), flush=True)
env = dict(os.environ, MC_ENVIRONMENT='test')
proc = subprocess.Popen([str(EXE)], env=env)
time.sleep(15)
try:
    windows = Desktop(backend='uia').windows()
    print([w.window_text() for w in windows], flush=True)
    main = next(w for w in windows if NAME in w.window_text() or w.element_info.process_id == proc.pid)
    rows = dump(main)
    (OUT / 'uia-tree.json').write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding='utf-8')
    print(len(rows), 'elements; with id:', sum(bool(r['id']) for r in rows), flush=True)
except Exception as error:
    print('ERR', repr(error), flush=True)
    (OUT / 'error.txt').write_text(repr(error))
finally:
    subprocess.run(['taskkill', '/F', '/IM', f'{NAME}.exe'], capture_output=True)
