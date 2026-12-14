"""mitmdump addon: simulates Meta Graph, Google OAuth + Sheets and the updater endpoints.

Scenarios are read from a JSON control file on every request, so a script can switch them live:
  {"meta": "accept|refuse|auth|ratelimit|down|timeout|drop", "google": ..., "sheets": ..., "updates": {...}}
Every flow is appended to a JSONL log. Any host not simulated is killed; no upstream connection is ever made.
"""
import base64, json, os, re, time
from pathlib import Path
from urllib.parse import urlparse, parse_qs, unquote
from mitmproxy import http

BASE = Path(os.environ["NETLAB_DIR"])
CONTROL = BASE / "control.json"
LOG = BASE / "flows.jsonl"
FIXTURES = BASE / "fixtures"

def control() -> dict:
    try:
        return json.loads(CONTROL.read_text())
    except Exception:
        return {}

def log(**kw):
    with LOG.open("a") as f:
        f.write(json.dumps({"t": round(time.time(), 2), **kw}, ensure_ascii=False) + "\n")

def sheet_grid():
    return json.loads((BASE / "sheet.json").read_text())

def save_grid(g):
    (BASE / "sheet.json").write_text(json.dumps(g, ensure_ascii=False))

def trim(row):
    end = len(row)
    while end and row[end - 1] == "": end -= 1
    return row[:end]

def a1_to_rowcol(a1):
    m = re.fullmatch(r"([A-Za-z]+)(\d+)", a1)
    col = 0
    for ch in m[1].upper(): col = col * 26 + ord(ch) - 64
    return int(m[2]), col

def read_range(a1: str, major: str = "ROWS"):
    """A1 range after the tab name: 'A:A', 'C1', '5:5', 'A1:1', 'A2:CH2' ..."""
    g = sheet_grid()
    a1 = a1.split("!")[-1].strip("'")
    parts = a1.split(":")
    def cell(x):
        m = re.fullmatch(r"([A-Za-z]*)(\d*)", x)
        col = 0
        for ch in m[1].upper(): col = col * 26 + ord(ch) - 64
        return col or None, int(m[2]) if m[2] else None
    (c1, r1), (c2, r2) = cell(parts[0]), cell(parts[-1])
    single = len(parts) == 1
    c1 = c1 or 1; r1 = r1 or 1
    c2 = c1 if single else (c2 or 10**4); r2 = r1 if single else (r2 or len(g))
    out = []
    for r in range(r1, min(r2, len(g)) + 1):
        row = g[r - 1]
        out.append(trim([row[c - 1] if c <= len(row) else "" for c in range(c1, min(c2, max(len(row), c1)) + 1)]))
    while out and not out[-1]: out.pop()
    if major == "COLUMNS":
        width = max((len(r) for r in out), default=0)
        out = [trim([r[i] if i < len(r) else "" for r in out]) for i in range(width)]
    return {"range": a1, "majorDimension": major, "values": out}

def jr(flow, status, body):
    flow.response = http.Response.make(status, json.dumps(body).encode(), {"Content-Type": "application/json"})

def raw(flow, data, ctype):
    flow.response = http.Response.make(200, data, {"Content-Type": ctype})

def verify_jwt(jwt: str) -> bool:
    try:
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import padding
        h, p, s = jwt.split(".")
        pad = lambda x: x + "=" * (-len(x) % 4)
        pub = serialization.load_pem_public_key((FIXTURES / "sa_public.pem").read_bytes())
        pub.verify(base64.urlsafe_b64decode(pad(s)), f"{h}.{p}".encode(), padding.PKCS1v15(), hashes.SHA256())
        return True
    except Exception:
        return False

class Sim:
    def request(self, flow: http.HTTPFlow):
        host, path, method = flow.request.pretty_host, flow.request.path, flow.request.method
        c = control()
        entry = dict(host=host, method=method, path=path[:160])
        if host == "graph.facebook.com": return self.meta(flow, c, entry)
        if host == "oauth2.googleapis.com": return self.oauth(flow, c, entry)
        if host == "sheets.googleapis.com": return self.sheets(flow, c, entry)
        if host == "github.com": return self.updates(flow, c, entry)
        entry["verdict"] = "BLOCKED"
        log(**entry)
        flow.kill()

    def server_connect(self, data):
        log(host=str(data.server.address), verdict="UPSTREAM-CONNECT-KILLED")
        data.server.error = "netlab: upstream blocked"

    def meta(self, flow, c, entry):
        mode = c.get("meta", "accept")
        body = parse_qs(flow.request.get_text())
        entry.update(scenario=f"meta:{mode}", token_seen=bool(body.get("access_token")),
                     test_event_code=(body.get("test_event_code") or [None])[0],
                     event=json.loads(body["data"][0])[0].get("event_name") if "data" in body else None)
        log(**entry)
        if mode == "drop": return flow.kill()
        if mode == "timeout": time.sleep(float(c.get("timeout_seconds", 40)))
        if mode == "down": return jr(flow, 503, {"error": {"message": "Service temporarily unavailable", "type": "OAuthException", "code": 2, "is_transient": True, "fbtrace_id": "NETLABdown"}})
        if mode == "ratelimit": return jr(flow, 400, {"error": {"message": "(#4) Application request limit reached", "type": "OAuthException", "code": 4, "fbtrace_id": "NETLABrate"}})
        if mode == "auth": return jr(flow, 400, {"error": {"message": "Error validating access token: Session has expired", "type": "OAuthException", "code": 190, "error_subcode": 463, "fbtrace_id": "NETLABauth"}})
        if mode == "refuse": return jr(flow, 400, {"error": {"message": "Invalid parameter", "type": "OAuthException", "code": 100, "error_subcode": 2804003, "error_user_title": "Evento recusado", "fbtrace_id": "NETLABrefuse"}})
        return jr(flow, 200, {"events_received": 1, "messages": [], "fbtrace_id": "NETLABok"})

    def oauth(self, flow, c, entry):
        mode = c.get("google", "ok")
        entry["scenario"] = f"google-oauth:{mode}"
        entry["jwt_signature_verified"] = verify_jwt((parse_qs(flow.request.get_text()).get("assertion") or [""])[0])
        log(**entry)
        if mode == "drop": return flow.kill()
        if mode == "invalid": return jr(flow, 400, {"error": "invalid_grant", "error_description": "Invalid JWT Signature."})
        return jr(flow, 200, {"access_token": "netlab-fake-access-token", "expires_in": 3599, "token_type": "Bearer"})

    def sheets(self, flow, c, entry):
        mode = c.get("sheets", "ok")
        entry["scenario"] = f"sheets:{mode}"
        entry["auth_header_is_fake_token"] = flow.request.headers.get("Authorization") == "Bearer netlab-fake-access-token"
        log(**entry)
        if mode == "drop": return flow.kill()
        if mode == "quota": return jr(flow, 429, {"error": {"code": 429, "message": "Quota exceeded", "status": "RESOURCE_EXHAUSTED"}})
        if mode == "forbidden": return jr(flow, 403, {"error": {"code": 403, "message": "The caller does not have permission", "status": "PERMISSION_DENIED"}})
        u = urlparse(flow.request.url); p = unquote(u.path); q = parse_qs(u.query)
        major = q.get("majorDimension", ["ROWS"])[0]
        m = re.fullmatch(r"/v4/spreadsheets/([^/:]+)", p)
        if m:
            return jr(flow, 200, {"spreadsheetId": m[1], "properties": {"title": "Planilha de teste"},
                "sheets": [{"properties": {"sheetId": 0, "title": "Cadastro", "index": 0, "sheetType": "GRID",
                                           "gridProperties": {"rowCount": len(sheet_grid()), "columnCount": 86}}}]})
        if p.endswith("/values:batchGet"):
            return jr(flow, 200, {"valueRanges": [read_range(r, major) for r in q.get("ranges", [])]})
        if p.endswith("/values:batchUpdate"):
            g = sheet_grid()
            for item in json.loads(flow.request.get_text())["data"]:
                r, col = a1_to_rowcol(item["range"].split("!")[-1])
                while len(g) < r: g.append([])
                g[r - 1].extend([""] * (col - len(g[r - 1]))); g[r - 1][col - 1] = item["values"][0][0]
            save_grid(g)
            return jr(flow, 200, {"totalUpdatedCells": 1})
        m = re.fullmatch(r"/v4/spreadsheets/[^/:]+/values/(.+)", p)
        if m and flow.request.method == "GET":
            return jr(flow, 200, read_range(m[1], major))
        log(host=flow.request.pretty_host, path=p, verdict="UNHANDLED-SHEETS-ROUTE")
        return jr(flow, 404, {"error": {"code": 404, "message": "netlab: unhandled route"}})

    def updates(self, flow, c, entry):
        u = c.get("updates", {}); p = flow.request.path
        if p.endswith("/releases/latest/download/latest.json"):
            mode = u.get("manifest", "signed"); entry["scenario"] = f"manifest:{mode}"; log(**entry)
            if mode == "drop": return flow.kill()
            if mode == "http500": return jr(flow, 500, {"message": "netlab"})
            return raw(flow, (FIXTURES / ("manifest-unsigned.json" if mode == "unsigned" else "manifest-signed.json")).read_bytes(), "application/json")
        if "/releases/download/" in p:
            dmode = u.get("download", "ok"); entry["scenario"] = f"download:{dmode}"; log(**entry)
            data = (FIXTURES / "asset.zip").read_bytes()
            if dmode == "drop": return flow.kill()
            if dmode == "404": return jr(flow, 404, {"message": "Not Found"})
            if dmode == "truncated": data = data[: len(data) // 2]
            if dmode == "tampered": data = bytes([data[0] ^ 1]) + data[1:]
            return raw(flow, data, "application/zip")
        entry["verdict"] = "BLOCKED-github"; log(**entry); flow.kill()

addons = [Sim()]
