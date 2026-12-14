"""mitmdump addon that stands in for Meta's Graph API, Google OAuth and Google Sheets.

The behaviour of each service is read from control.json on every request, so a test can change it while the
app is open: {"meta": "accept|refuse|auth|ratelimit|down|drop", "google": "ok|invalid|drop", "sheets": "ok|drop|quota|forbidden"}.
Every request is appended to flows.jsonl. A host that is not simulated is killed and no connection to a real
server is ever opened."""

import base64
import json
import os
import re
import time
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from mitmproxy import http

BASE = Path(os.environ['NETMOCK_DIR'])
CONTROL, LOG, FIXTURES = BASE / 'control.json', BASE / 'flows.jsonl', BASE / 'fixtures'


def control() -> dict:
    try:
        return json.loads(CONTROL.read_text())
    except Exception:
        return {}


def log(**fields) -> None:
    with LOG.open('a', encoding='utf-8') as out:
        out.write(json.dumps({'t': round(time.time(), 2), **fields}, ensure_ascii=False) + '\n')


def grid() -> list[list[str]]:
    return json.loads((BASE / 'sheet.json').read_text(encoding='utf-8'))


def trim(row: list[str]) -> list[str]:
    end = len(row)
    while end and row[end - 1] == '':
        end -= 1
    return row[:end]


def a1_to_rowcol(a1: str) -> tuple[int, int]:
    match = re.fullmatch(r'([A-Za-z]+)(\d+)', a1)
    col = 0
    for letter in match[1].upper():
        col = col * 26 + ord(letter) - 64
    return int(match[2]), col


def read_range(a1: str, major: str = 'ROWS') -> dict:
    """An A1 range after the tab name: 'A:A', 'C1', '5:5', 'A1:1', 'A2:CH2'."""
    rows = grid()
    a1 = a1.split('!')[-1].strip("'")
    parts = a1.split(':')

    def cell(text: str) -> tuple[int | None, int | None]:
        match = re.fullmatch(r'([A-Za-z]*)(\d*)', text)
        col = 0
        for letter in match[1].upper():
            col = col * 26 + ord(letter) - 64
        return col or None, int(match[2]) if match[2] else None

    (c1, r1), (c2, r2) = cell(parts[0]), cell(parts[-1])
    single = len(parts) == 1
    c1, r1 = c1 or 1, r1 or 1
    c2 = c1 if single else (c2 or 10 ** 4)
    r2 = r1 if single else (r2 or len(rows))
    out = []
    for r in range(r1, min(r2, len(rows)) + 1):
        row = rows[r - 1]
        out.append(trim([row[c - 1] if c <= len(row) else '' for c in range(c1, min(c2, max(len(row), c1)) + 1)]))
    while out and not out[-1]:
        out.pop()
    if major == 'COLUMNS':
        width = max((len(r) for r in out), default=0)
        out = [trim([r[i] if i < len(r) else '' for r in out]) for i in range(width)]
    return {'range': a1, 'majorDimension': major, 'values': out}


def answer(flow: http.HTTPFlow, status: int, body: dict) -> None:
    flow.response = http.Response.make(status, json.dumps(body).encode(), {'Content-Type': 'application/json'})


def jwt_is_signed_by_the_fake_account(jwt: str) -> bool:
    try:
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import padding
        header, payload, signature = jwt.split('.')
        pad = lambda text: text + '=' * (-len(text) % 4)
        key = serialization.load_pem_public_key((FIXTURES / 'sa_public.pem').read_bytes())
        key.verify(base64.urlsafe_b64decode(pad(signature)), f'{header}.{payload}'.encode(), padding.PKCS1v15(), hashes.SHA256())
        return True
    except Exception:
        return False


META_ERRORS = {
    'down': (503, {'error': {'message': 'Service temporarily unavailable', 'type': 'OAuthException', 'code': 2, 'is_transient': True, 'fbtrace_id': 'MOCKdown'}}),
    'ratelimit': (400, {'error': {'message': '(#4) Application request limit reached', 'type': 'OAuthException', 'code': 4, 'fbtrace_id': 'MOCKrate'}}),
    'auth': (400, {'error': {'message': 'Error validating access token: Session has expired', 'type': 'OAuthException', 'code': 190, 'error_subcode': 463, 'fbtrace_id': 'MOCKauth'}}),
    'refuse': (400, {'error': {'message': 'Invalid parameter', 'type': 'OAuthException', 'code': 100, 'error_subcode': 2804003, 'fbtrace_id': 'MOCKrefuse'}}),
}


class Simulation:
    def request(self, flow: http.HTTPFlow) -> None:
        host, path = flow.request.pretty_host, flow.request.path
        entry = {'host': host, 'method': flow.request.method, 'path': path[:160]}
        if host == 'graph.facebook.com':
            return self.meta(flow, entry)
        if host == 'oauth2.googleapis.com':
            return self.oauth(flow, entry)
        if host == 'sheets.googleapis.com':
            return self.sheets(flow, entry)
        entry['verdict'] = 'BLOCKED'
        log(**entry)
        flow.kill()

    def server_connect(self, data) -> None:
        log(host=str(data.server.address), verdict='UPSTREAM-CONNECT-KILLED')
        data.server.error = 'netmock: upstream blocked'

    def meta(self, flow: http.HTTPFlow, entry: dict) -> None:
        mode = control().get('meta', 'accept')
        form = parse_qs(flow.request.get_text())
        event = json.loads(form['data'][0])[0] if 'data' in form else {}
        entry.update(scenario=f'meta:{mode}', event_name=event.get('event_name'), user_data=sorted(event.get('user_data', {})),
                     order=event.get('custom_data', {}).get('order_id') or event.get('event_id'), token_seen=bool(form.get('access_token')))
        log(**entry)
        if mode == 'drop':
            return flow.kill()
        if mode in META_ERRORS:
            return answer(flow, *META_ERRORS[mode])
        answer(flow, 200, {'events_received': 1, 'messages': [], 'fbtrace_id': 'MOCKok'})

    def oauth(self, flow: http.HTTPFlow, entry: dict) -> None:
        mode = control().get('google', 'ok')
        entry.update(scenario=f'google-oauth:{mode}', jwt_signature_verified=jwt_is_signed_by_the_fake_account((parse_qs(flow.request.get_text()).get('assertion') or [''])[0]))
        log(**entry)
        if mode == 'drop':
            return flow.kill()
        if mode == 'invalid':
            return answer(flow, 400, {'error': 'invalid_grant', 'error_description': 'Invalid JWT Signature.'})
        answer(flow, 200, {'access_token': 'netmock-fake-access-token', 'expires_in': 3599, 'token_type': 'Bearer'})

    def sheets(self, flow: http.HTTPFlow, entry: dict) -> None:
        mode = control().get('sheets', 'ok')
        entry['scenario'] = f'sheets:{mode}'
        log(**entry)
        if mode == 'drop':
            return flow.kill()
        if mode == 'quota':
            return answer(flow, 429, {'error': {'code': 429, 'message': 'Quota exceeded', 'status': 'RESOURCE_EXHAUSTED'}})
        if mode == 'forbidden':
            return answer(flow, 403, {'error': {'code': 403, 'message': 'The caller does not have permission', 'status': 'PERMISSION_DENIED'}})
        url = urlparse(flow.request.url)
        path, query = unquote(url.path), parse_qs(url.query)
        major = query.get('majorDimension', ['ROWS'])[0]
        if re.fullmatch(r'/v4/spreadsheets/([^/:]+)', path):
            return answer(flow, 200, {'spreadsheetId': path.rsplit('/', 1)[-1], 'properties': {'title': 'Planilha de teste'},
                                      'sheets': [{'properties': {'sheetId': 0, 'title': 'Cadastro', 'index': 0, 'sheetType': 'GRID',
                                                                 'gridProperties': {'rowCount': len(grid()), 'columnCount': 86}}}]})
        if path.endswith('/values:batchGet'):
            return answer(flow, 200, {'valueRanges': [read_range(r, major) for r in query.get('ranges', [])]})
        if path.endswith('/values:batchUpdate'):
            rows = grid()
            for item in json.loads(flow.request.get_text())['data']:
                row, col = a1_to_rowcol(item['range'].split('!')[-1])
                while len(rows) < row:
                    rows.append([])
                rows[row - 1].extend([''] * (col - len(rows[row - 1])))
                rows[row - 1][col - 1] = item['values'][0][0]
            (BASE / 'sheet.json').write_text(json.dumps(rows, ensure_ascii=False), encoding='utf-8')
            return answer(flow, 200, {'totalUpdatedCells': 1})
        match = re.fullmatch(r'/v4/spreadsheets/[^/:]+/values/(.+)', path)
        if match and flow.request.method == 'GET':
            return answer(flow, 200, read_range(match[1], major))
        log(host=flow.request.pretty_host, path=path, verdict='UNHANDLED-SHEETS-ROUTE')
        answer(flow, 404, {'error': {'code': 404, 'message': 'netmock: unhandled route'}})


addons = [Simulation()]
