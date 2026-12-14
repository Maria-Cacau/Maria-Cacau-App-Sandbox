"""The installed app in its normal mode, talking to simulated services.

The app runs without MC_ENVIRONMENT=test, on a data folder this module seeds, and reaches Meta, Google OAuth and
Google Sheets through a local mitmdump chosen only by environment variables. The simulation answers as those
services, records every request, and kills any other host: nothing leaves the machine. mitmproxy is installed on
the first scenario that asks for it, from the pinned requirements next to this file."""

import atexit
import datetime
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time
import zoneinfo

HERE = pathlib.Path(__file__).parent
PORT = 18081
TIMEZONE_NAME = 'America/Sao_Paulo'  # the zone the app counts "today" and the 7-day Meta window in
DATA_FOLDER = '.mariacacau'
SHEET_ID, SHEET_NAME = 'planilha-de-teste', 'Planilha de teste'
OTHER_ID, OTHER_NAME = 'outra-planilha', 'Outra planilha'
CERTIFICATE_FILE = 'valid.json'
META_ORDERS_PREFIX = '91'
GENERIC_READY = 'Credenciais'


def today() -> datetime.date:
    """Today in the app's zone. Needs tzdata on Windows, which `install_tools` brings."""
    return datetime.datetime.now(zoneinfo.ZoneInfo(TIMEZONE_NAME)).date()


def install_tools() -> None:
    """The pinned packages the simulation needs (mitmproxy, cryptography, tzdata); a no-op when they are there."""
    subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', '-r', str(HERE / 'requirements.txt')], check=True)


def mitmdump() -> str:
    return shutil.which('mitmdump') or str(pathlib.Path(sys.executable).parent / 'Scripts' / 'mitmdump.exe')


def shifted_sheet() -> list[list[str]]:
    """The fake sheet of the test environment with the payment dates of the Meta orders moved to today: the committed
    file was generated on `generated_on`, and the Meta window is counted in days from the payment."""
    data = json.loads((HERE / 'sheet.json').read_text(encoding='utf-8'))
    header, rows = data['header'], data['rows']
    moved = today() - datetime.datetime.strptime(data['generated_on'], '%d/%m/%Y').date()
    payment = header.index('data 1ªpgto')
    for row in rows:
        if row[0].startswith(META_ORDERS_PREFIX) and row[payment]:
            row[payment] = (datetime.datetime.strptime(row[payment], '%d/%m/%Y').date() + moved).strftime('%d/%m/%Y')
    return [header, *rows]


def service_account(work: pathlib.Path, valid: bool = True) -> str:
    """Writes the fake service account (own RSA key, public half kept to verify what the app signs) and returns its JSON."""
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import rsa

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode()
    if valid:  # only the key of the account the simulation knows is kept to verify signatures
        (work / 'fixtures' / 'sa_public.pem').write_bytes(key.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
    return json.dumps({'type': 'service_account', 'project_id': 'netmock-fake', 'private_key_id': 'netmockfake0001', 'private_key': pem if valid else 'not a private key',
                       'client_email': 'store@example.com', 'client_id': '000', 'token_uri': 'https://oauth2.googleapis.com/token'})


class Simulation:
    """One mitmdump for the whole run; a scenario changes what it answers with `control` while the app is open."""

    def __init__(self) -> None:
        self.work = pathlib.Path(os.environ.get('RUNNER_TEMP', tempfile.gettempdir())) / 'netmock'
        self.process: subprocess.Popen | None = None
        self.account = ''

    def start(self) -> None:
        if self.process and self.process.poll() is None:
            return
        install_tools()
        shutil.rmtree(self.work, ignore_errors=True)
        (self.work / 'fixtures').mkdir(parents=True)
        self.account = service_account(self.work)
        self.reset_sheet()
        self.control()
        self.process = subprocess.Popen(
            [mitmdump(), '-q', '--listen-host', '127.0.0.1', '--listen-port', str(PORT), '--set', f'confdir={self.work / "confdir"}',
             '--set', 'connection_strategy=lazy', '-s', str(HERE / 'addon.py')],
            env=dict(os.environ, NETMOCK_DIR=str(self.work)), stdout=(self.work / 'mitm.log').open('w'), stderr=subprocess.STDOUT)
        ca = self.work / 'confdir' / 'mitmproxy-ca-cert.pem'
        end = time.time() + 60
        while not ca.exists() and time.time() < end:
            time.sleep(0.3)
        if not ca.exists():
            raise RuntimeError(f'mitmdump did not start: {(self.work / "mitm.log").read_text()[-300:]}')
        time.sleep(2)
        atexit.register(self.stop)

    def stop(self) -> None:
        if self.process and self.process.poll() is None:
            self.process.terminate()
        self.process = None

    def reset_sheet(self) -> None:
        (self.work / 'sheet.json').write_text(json.dumps(shifted_sheet(), ensure_ascii=False), encoding='utf-8')

    def reset_flows(self) -> None:
        """Forgets what the services received so far, so a scenario counts only its own requests."""
        (self.work / 'flows.jsonl').write_text('', encoding='utf-8')

    def control(self, **settings: str) -> None:
        """What each service answers from now on; anything not given answers normally."""
        (self.work / 'control.json').write_text(json.dumps(settings))

    def flows(self, host: str = '') -> list[dict]:
        path = self.work / 'flows.jsonl'
        rows = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()] if path.exists() else []
        return [r for r in rows if not host or r.get('host') == host]

    def meta_events(self) -> list[dict]:
        """What Meta received: one row per POST to the events endpoint."""
        return [r for r in self.flows('graph.facebook.com') if r.get('method') == 'POST']

    def assert_clean(self) -> None:
        """Fails when the app asked for something the simulation does not answer: a host it does not simulate, or a route of Sheets it does not know."""
        unanswered = [f'{r.get("host")}{r.get("path", "")}: {r["verdict"]}' for r in self.flows() if r.get('verdict')]
        if unanswered:
            raise RuntimeError(f'requests nobody answered: {unanswered[:5]}')

    @staticmethod
    def stored() -> dict:
        """What the app really keeps on disk: whether a certificate is stored, the saved sheets and the one in use."""
        folder = pathlib.Path.home() / DATA_FOLDER

        def read(name: str, default):
            path = folder / f'{name}.json'
            return json.loads(path.read_text(encoding='utf-8')) if path.is_file() else default

        return {'certificate': (folder / 'google-credentials.credential').is_file(), 'sheets': [(s['nome'], s['sheet_id']) for s in read('sheets', [])],
                'active': read('active-sheet', '')}

    def assert_certificate_and_sheet_stored(self) -> dict:
        """The app's data folder holds a certificate and the test sheet, in use."""
        stored = self.stored()
        if not stored['certificate'] or stored['sheets'] != [(SHEET_NAME, SHEET_ID)] or stored['active'] != SHEET_ID:
            raise AssertionError(f'a stored certificate and the test sheet in use were expected: {stored}')
        return stored

    def environment(self) -> dict:
        ca = str(self.work / 'confdir' / 'mitmproxy-ca-cert.pem')
        env = {k: v for k, v in os.environ.items() if k != 'MC_ENVIRONMENT'}
        env.update(HTTPS_PROXY=f'http://127.0.0.1:{PORT}', HTTP_PROXY=f'http://127.0.0.1:{PORT}', REQUESTS_CA_BUNDLE=ca, SSL_CERT_FILE=ca, NO_PROXY='127.0.0.1,localhost')
        return env

    def seed(self, *, certificate: str = 'valid', sheets: tuple[tuple[str, str], ...] = ((SHEET_NAME, SHEET_ID),), active: str = SHEET_ID, meta: bool = True) -> None:
        """The files a configured install holds, in the folder the app uses outside the test environment.

        certificate: 'valid' | 'unreadable' (a key the app cannot load) | '' (none). Secrets go to files, so the system's
        credential store is never touched. A real user folder is never overwritten: only a CI runner is seeded."""
        if os.environ.get('CI') != 'true':
            raise RuntimeError('refusing to seed the data folder of the app outside a CI runner')
        folder = pathlib.Path.home() / DATA_FOLDER
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir(parents=True)
        index = {}
        if certificate:
            account = self.account if certificate == 'valid' else service_account(self.work, valid=False)
            (folder / 'google-credentials.credential').write_text(account)
            (folder / 'google-credentials-file.json').write_text(json.dumps(CERTIFICATE_FILE))
            index['google-credentials'] = 'file'
        if meta:
            (folder / 'meta-access-token.credential').write_text('NETMOCK-FAKE-META-TOKEN')
            (folder / 'meta-settings.json').write_text(json.dumps({'dataset_id': '123456789012345'}))
            index['meta-access-token'] = 'file'
        (folder / 'storage-index').write_text(json.dumps(index))
        if sheets:
            (folder / 'sheets.json').write_text(json.dumps([{'nome': name, 'sheet_id': sid} for name, sid in sheets]))
            (folder / 'active-sheet.json').write_text(json.dumps(active))


SIMULATION = Simulation()


def prepared(*, ready: str = GENERIC_READY, control: dict | None = None, **seed):
    """The `environment` of a scenario: starts the simulation once, seeds the data folder, sets what the services answer
    from the start (`control`) and gives the launch its environment. After the run the engine calls its `check`."""
    def prepare() -> tuple[dict, str]:
        SIMULATION.start()
        SIMULATION.reset_sheet()
        SIMULATION.reset_flows()
        SIMULATION.control(**(control or {}))
        SIMULATION.seed(**seed)
        return SIMULATION.environment(), ready
    prepare.check = SIMULATION.assert_clean
    return prepare
