"""Arquivos de certificado falsos para os testes: o conteúdo não tem material de chave real."""

import json
from pathlib import Path


def write_certificate(directory: Path, name: str, account: str) -> Path:
    path = directory / name
    path.write_text(
        json.dumps({
            "type": "service_account",
            "project_id": "example-project",
            "client_email": account,
            "private_key": "fake-test-certificate-no-key-material",
        }),
        encoding="utf-8",
    )
    return path


def write_invalid_certificate(directory: Path, name: str) -> Path:
    path = directory / name
    path.write_text("this file is not a certificate", encoding="utf-8")
    return path
