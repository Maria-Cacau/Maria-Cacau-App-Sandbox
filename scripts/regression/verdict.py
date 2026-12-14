"""Exits 1 when any validated scenario failed (or none was validated). Usage: verdict.py <evidence dir>"""

import json
import pathlib
import sys

results = json.loads((pathlib.Path(sys.argv[1]) / 'results.json').read_text(encoding='utf-8'))
failed = [r['id'] for r in results['results'] if not r['ok']]
if failed or not results['results']:
    print(f'Validate FAILED: {failed or "no scenario validated"}')
    sys.exit(1)
print(f'Validate passed: {len(results["results"])} scenarios')
