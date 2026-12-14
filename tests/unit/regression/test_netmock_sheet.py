"""A planilha falsa que a regressão do app instalado serve em `tests/regression/netmock/sheet.json` é a do ambiente de teste.

Cenário:
- a planilha guardada, com as datas de 1º pagamento dos pedidos da Meta deslocadas para hoje, é igual à de `maria_cacau.testing.data`.
"""

import importlib.util
from pathlib import Path

import pytest

from maria_cacau.testing.data import HEADER, ROWS

_SESSION = Path(__file__).parents[2] / "regression" / "netmock" / "session.py"


def test_the_committed_sheet_is_the_one_of_the_test_environment():
    spec = importlib.util.spec_from_file_location("netmock_session", _SESSION)
    session = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(session)

    assert session.shifted_sheet() == [HEADER, *ROWS]


def _session():
    spec = importlib.util.spec_from_file_location("netmock_session", _SESSION)
    session = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(session)
    return session


def test_a_request_nobody_answered_fails_the_run(tmp_path):
    simulation = _session().Simulation()
    simulation.work = tmp_path
    (tmp_path / "flows.jsonl").write_text('{"host": "graph.facebook.com", "method": "POST"}\n{"host": "sheets.googleapis.com", "path": "/v4/x", "verdict": "UNHANDLED-SHEETS-ROUTE"}\n')

    with pytest.raises(RuntimeError, match="UNHANDLED-SHEETS-ROUTE"):
        simulation.assert_clean()


def test_an_account_the_app_cannot_load_does_not_replace_the_key_the_simulation_verifies_with(tmp_path):
    session = _session()
    (tmp_path / "fixtures").mkdir()
    session.service_account(tmp_path)
    kept = (tmp_path / "fixtures" / "sa_public.pem").read_bytes()

    session.service_account(tmp_path, valid=False)

    assert (tmp_path / "fixtures" / "sa_public.pem").read_bytes() == kept


def test_the_app_is_sent_through_the_proxy_for_http_too():
    environment = _session().Simulation().environment()

    assert environment["HTTP_PROXY"] == environment["HTTPS_PROXY"]


def _world(monkeypatch, tmp_path, **seed):
    session = _session()
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "home")
    monkeypatch.setenv("CI", "true")
    simulation = session.Simulation()
    simulation.work = tmp_path / "work"
    (simulation.work / "fixtures").mkdir(parents=True)
    simulation.account = session.service_account(simulation.work)
    simulation.seed(**seed)
    return simulation


def test_the_dado_of_the_refused_certificate_holds_only_with_a_certificate_and_a_sheet(monkeypatch, tmp_path):
    assert _world(monkeypatch, tmp_path / "ok", certificate="unreadable").assert_certificate_and_sheet_stored()["certificate"]
    with pytest.raises(AssertionError):  # the world of "Abrir sem certificado"
        _world(monkeypatch, tmp_path / "no-certificate", certificate="").assert_certificate_and_sheet_stored()
    with pytest.raises(AssertionError):  # the world of "Abrir com certificado e sem planilha"
        _world(monkeypatch, tmp_path / "no-sheet", certificate="valid", sheets=(), active="").assert_certificate_and_sheet_stored()
