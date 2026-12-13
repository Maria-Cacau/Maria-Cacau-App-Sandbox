"""Tiny PyQt6 probe compiled like the real app: records what works inside an MSIX container."""

import ctypes
import json
import os
import sys
import traceback
from pathlib import Path

from PyQt6.QtCore import QTimer, QUrl, QSysInfo
from PyQt6.QtNetwork import QNetworkAccessManager, QNetworkRequest, QSslSocket
from PyQt6.QtWidgets import QApplication, QLabel

PUBLIC = Path(r"C:\Users\Public\mcprobe")
RESULT = {}


def step(name, fn):
    try:
        RESULT[name] = fn()
    except Exception as exc:  # noqa: BLE001 - the probe records every failure
        RESULT[name] = {"error": repr(exc), "trace": traceback.format_exc()}


def package_identity():
    length = ctypes.c_uint32(0)
    code = ctypes.windll.kernel32.GetCurrentPackageFullName(ctypes.byref(length), None)
    return {"code": code, "packaged": code == 122}  # 122 = packaged, 15700 = not packaged


def write_probe(base, label):
    folder = Path(base) / "MCProbe"
    folder.mkdir(parents=True, exist_ok=True)
    file = folder / "write_test.txt"
    file.write_text("hello", encoding="utf-8")
    return {"path": str(file), "readback": file.read_text(encoding="utf-8")}


def write_next_to_exe():
    file = Path(sys.argv[0]).resolve().parent / "write_test.txt"
    file.write_text("hello", encoding="utf-8")
    return {"path": str(file), "ok": True}


def keyring_probe():
    import keyring
    from keyring.backends.Windows import WinVaultKeyring

    keyring.set_keyring(WinVaultKeyring())
    keyring.set_password("mcprobe-service", "mcprobe-user", "secret-from-package")
    value = keyring.get_password("mcprobe-service", "mcprobe-user")
    return {"roundtrip_ok": value == "secret-from-package"}


def zoneinfo_probe():
    from zoneinfo import ZoneInfo
    import datetime

    return str(datetime.datetime.now(ZoneInfo("America/Sao_Paulo")))


def requests_probe():
    import requests

    response = requests.get("https://api.github.com/zen", timeout=15, headers={"User-Agent": "mcprobe"})
    return {"status": response.status_code, "body": response.text[:80]}


def finish(app):
    RESULT["qt_ssl"] = {
        "supportsSsl": QSslSocket.supportsSsl(),
        "backend": QSslSocket.activeBackend(),
        "build": QSslSocket.sslLibraryBuildVersionString(),
    }
    out = json.dumps(RESULT, indent=2, ensure_ascii=False)
    PUBLIC.mkdir(parents=True, exist_ok=True)
    (PUBLIC / "result_inside.json").write_text(out, encoding="utf-8")
    try:
        local = Path(os.environ["LOCALAPPDATA"]) / "MCProbe"
        local.mkdir(parents=True, exist_ok=True)
        (local / "result.json").write_text(out, encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass


def main():
    app = QApplication(sys.argv)
    label = QLabel("MSIX PROBE running")
    label.resize(400, 100)
    label.show()

    RESULT["exe"] = sys.argv[0]
    RESULT["localappdata_env"] = os.environ.get("LOCALAPPDATA")
    step("package_identity", package_identity)
    step("write_localappdata", lambda: write_probe(os.environ["LOCALAPPDATA"], "local"))
    step("write_appdata", lambda: write_probe(os.environ["APPDATA"], "roaming"))
    step("write_documents", lambda: write_probe(Path.home() / "Documents", "docs"))
    step("write_next_to_exe", write_next_to_exe)
    step("keyring", keyring_probe)
    step("zoneinfo", zoneinfo_probe)
    step("requests_https", requests_probe)

    manager = QNetworkAccessManager()
    request = QNetworkRequest(QUrl("https://api.github.com/zen"))
    request.setRawHeader(b"User-Agent", b"mcprobe")
    reply = manager.get(request)

    def on_reply():
        RESULT["qt_https"] = {
            "error": reply.error().name,
            "errorString": reply.errorString(),
            "status": reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute),
            "body": bytes(reply.readAll()).decode("utf-8", "replace")[:80],
        }
        finish(app)

    reply.finished.connect(on_reply)
    QTimer.singleShot(20000, lambda: (RESULT.setdefault("qt_https", {"error": "timeout"}), finish(app)))
    QTimer.singleShot(120000, app.quit)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
