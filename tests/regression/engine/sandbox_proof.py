"""Sandbox only, never in the app repository: what the proof runs need besides the live Notion scenarios.

tests/regression/proof.json (optional)
  extra  scenarios injected locally into the run, as {id, title, text}: they are not in Notion
  only   ids to run (the others are neither run nor reported), for a probe run
  feature_probe  true: one call to the Notion API for the `Feature` page of one scenario; prints the HTTP status and the page title only
"""

import json
import pathlib
import urllib.error
import urllib.request

import notion


def request(token: str, method: str, path: str, body=None) -> tuple[int, dict]:
    req = urllib.request.Request(notion.API + path, data=json.dumps(body).encode() if body is not None else None, method=method,
                                 headers={'Authorization': f'Bearer {token}', 'Notion-Version': notion.VERSION, 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=60) as answer:
            return answer.status, json.load(answer)
    except urllib.error.HTTPError as error:
        return error.code, {}


def feature_probe(token: str, data_source: str, known: str = '') -> None:
    status, found = request(token, 'POST', f'/v1/data_sources/{data_source}/query', {'page_size': 100, 'filter': notion.FILTER})
    linked = [p['properties']['Feature']['relation'][0]['id'] for p in found.get('results', []) if p['properties'].get('Feature', {}).get('relation')]
    print(f'FEATURE PROBE: scenario query HTTP {status}, {len(found.get("results", []))} scenarios, {len(linked)} with a Feature relation')
    if not linked and not known:
        return
    status, page = request(token, 'GET', f'/v1/pages/{(linked or [known])[0]}')
    title = ''.join(t['plain_text'] for p in page.get('properties', {}).values() if p['type'] == 'title' for t in p['title']) if status == 200 else ''
    print(f'FEATURE PROBE: Feature page HTTP {status}, title {title!r}')


def apply(data: dict, env: dict, tests: pathlib.Path) -> list[str]:
    """Adds the injected scenarios to `data` and returns the ids to run only (empty = all)."""
    path = tests / 'proof.json'
    proof = json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}
    for extra in proof.get('extra', []):
        text = notion.normalize(extra['text'])
        data['scenarios'].append({'id': extra['id'], 'title': extra['title'], 'text': text, 'text_hash': notion.text_hash(text), 'last_edited': 'local'})
    if proof.get('feature_probe'):
        feature_probe(env.get('NOTION_TOKEN', '').strip(), env.get('NOTION_DATA_SOURCE', '').strip(), proof.get('feature_page_id', ''))
    return proof.get('only', [])
