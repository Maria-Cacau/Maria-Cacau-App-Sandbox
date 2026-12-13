"""Minimal PyQt6 app for the auto-update POC: holds the single-instance mutex, logs events,
tests HTTPS with QNetworkAccessManager and requests, and can download + launch an Inno installer."""

import ctypes
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

from PyQt6.QtCore import QEventLoop, QTimer, QUrl
from PyQt6.QtNetwork import QNetworkAccessManager, QNetworkRequest, QSslSocket
from PyQt6.QtWidgets import QApplication, QLabel

VERSION = "__VERSION__"
MUTEX_NAME = "McUpdatePocMutex"
LOG_DIR = Path(r"C:\Users\Public\mcpoc")


def log(event, **data):
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    record = {"t": datetime.now().isoformat(timespec="milliseconds"), "version": VERSION, "pid": os.getpid(), "event": event, **data}
    with open(LOG_DIR / "events.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")


def arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def create_mutex():
    handle = ctypes.windll.kernel32.CreateMutexW(None, False, MUTEX_NAME)
    return handle, ctypes.windll.kernel32.GetLastError()  # 183 = already existed


def zone_identifier(path):
    try:
        with open(path + ":Zone.Identifier", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return None


def qt_get(url, dest=None, accept=b"application/octet-stream"):
    nam = QNetworkAccessManager()
    request = QNetworkRequest(QUrl(url))
    request.setAttribute(QNetworkRequest.Attribute.RedirectPolicyAttribute, QNetworkRequest.RedirectPolicy.NoLessSafeRedirectPolicy)
    request.setRawHeader(b"User-Agent", f"McUpdatePoc/{VERSION}".encode())
    request.setRawHeader(b"Accept", accept)
    reply = nam.get(request)
    digest, size = hashlib.sha256(), 0
    out = open(dest, "wb") if dest else None
    loop = QEventLoop()

    def drain():
        nonlocal size
        chunk = bytes(reply.readAll())
        digest.update(chunk)
        size += len(chunk)
        if out:
            out.write(chunk)

    reply.readyRead.connect(drain)
    reply.finished.connect(loop.quit)
    QTimer.singleShot(180000, loop.quit)
    loop.exec()
    drain()
    if out:
        out.close()
    result = {
        "client": "QNetworkAccessManager", "url": url, "final_host": urlparse(reply.url().toString()).netloc,
        "status": reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute),
        "error": reply.error().name, "error_string": reply.errorString(), "size": size, "sha256": digest.hexdigest(),
    }
    reply.deleteLater()
    return result


def requests_get(url):
    import requests

    digest, size = hashlib.sha256(), 0
    with requests.get(url, stream=True, timeout=60, headers={"User-Agent": f"McUpdatePoc/{VERSION}"}) as response:
        for chunk in response.iter_content(65536):
            digest.update(chunk)
            size += len(chunk)
        return {"client": "requests", "url": url, "final_host": urlparse(response.url).netloc, "status": response.status_code, "size": size, "sha256": digest.hexdigest()}


def ssl_info():
    return {"supportsSsl": QSslSocket.supportsSsl(), "backend": QSslSocket.activeBackend(), "build": QSslSocket.sslLibraryBuildVersionString()}


def net_test(url):
    log("net_test_start", ssl=ssl_info())
    for name, fn in (("qt_api", lambda: qt_get("https://api.github.com/zen", accept=b"*/*")), ("qt_asset", lambda: qt_get(url)), ("requests_asset", lambda: requests_get(url))):
        try:
            log("net_test", name=name, **fn())
        except Exception as exc:  # noqa: BLE001 - the POC records every failure
            log("net_test", name=name, error=repr(exc))


def launch_detached(command):
    breakaway = 0x01000000  # CREATE_BREAKAWAY_FROM_JOB
    base = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    for flags, label in ((base | breakaway, "with breakaway"), (base, "without breakaway")):
        try:
            proc = subprocess.Popen(command, creationflags=flags, close_fds=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return {"pid": proc.pid, "flags": label}
        except OSError as exc:
            log("launch_failed", flags=label, error=repr(exc))
    raise RuntimeError("could not start the installer")


def update(app, source, delay_ms, tag):
    log("update_start", source=urlparse(source).netloc or source, tag=tag)
    if source.startswith("https://"):
        dest = str(Path(tempfile.gettempdir()) / f"McUpdatePoc-Setup-{tag}.exe")
        result = qt_get(source, dest)
        log("download", dest=dest, zone_identifier=zone_identifier(dest), **result)
        if result["status"] != 200:
            return app.quit()
    else:
        dest = source
    setup_log = str(LOG_DIR / f"setup-{tag}.log")
    command = [dest, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS", f"/LOG={setup_log}"]
    log("launch_setup", command=command, **launch_detached(command))
    QTimer.singleShot(delay_ms, app.quit)


def main():
    app = QApplication(sys.argv)
    mutex, last_error = create_mutex()
    log("started", argv=sys.argv[1:], mutex_already_existed=last_error == 183, exe=sys.executable, ssl=ssl_info())
    if "--net-test" in sys.argv:
        net_test(arg("--net-test"))
        return 0
    label = QLabel(f"McUpdatePoc {VERSION}")
    label.show()
    if "--update-from" in sys.argv:
        QTimer.singleShot(500, lambda: update(app, arg("--update-from"), int(arg("--exit-delay-ms", "0")), arg("--tag", "x")))
    else:
        QTimer.singleShot(int(arg("--hold-seconds", "120")) * 1000, app.quit)
    code = app.exec()
    log("exit", code=code)
    return code


if __name__ == "__main__":
    sys.exit(main())
