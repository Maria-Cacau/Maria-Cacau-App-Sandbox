"""Writes the committed snapshot of the essential scenarios, using the local `ntn api` login.

Run it by hand when scenarios change; the snapshot keeps only ids, titles, texts, hashes and edit times."""

import json
import pathlib
import sys

import notion

OUT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else 'tests/regression/notion-snapshot.json')
scenarios = notion.read_all(notion.ntn_call)
OUT.write_text(json.dumps({'source': 'ntn api snapshot', 'scenarios': scenarios}, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
print(f'{len(scenarios)} essential scenarios saved to {OUT}')
