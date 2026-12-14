"""Scenarios step 1: reads the essential scenarios from Notion and saves them as scenarios.json.

With NOTION_TOKEN it calls the Notion API. Without it, it falls back to the committed snapshot and says so loudly."""

import json
import os
import pathlib
import sys
import datetime

import notion


def load(snapshot: pathlib.Path) -> dict:
    token = os.environ.get('NOTION_TOKEN', '').strip()
    if token:
        return {'source': 'notion-api', 'scenarios': notion.read_all(notion.api_call(token))}
    banner = 'NO NOTION_TOKEN: using the committed snapshot, NOT live Notion data. Scenario edits made after the snapshot are invisible.'
    print('!' * len(banner), banner, '!' * len(banner), sep='\n', flush=True)
    print(f'::warning title=Scenarios from snapshot::{banner}', flush=True)
    data = json.loads(snapshot.read_text(encoding='utf-8'))
    return {'source': 'snapshot', 'scenarios': data['scenarios']}


def main(out: pathlib.Path, snapshot: pathlib.Path) -> int:
    data = load(snapshot)
    data['generated'] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print(f'{len(data["scenarios"])} essential scenarios from {data["source"]} -> {out}')
    return 0


if __name__ == '__main__':
    sys.exit(main(pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])))
