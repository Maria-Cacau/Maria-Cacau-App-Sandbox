"""Writes SHA256SUMS for every file of the evidence dir (the uploaded artifact is the zip). Usage: sums.py <evidence dir>"""

import hashlib
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
files = sorted(p for p in root.rglob('*') if p.is_file() and p.name != 'SHA256SUMS')
lines = ''.join(f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(root).as_posix()}\n' for p in files)
(root / 'SHA256SUMS').write_text(lines, encoding='utf-8')
print(f'SHA256SUMS: {len(files)} files')
