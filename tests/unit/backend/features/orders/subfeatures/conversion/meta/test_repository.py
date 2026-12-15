"""`MetaRepository`: credencial e chamada à Conversions API.

Cenários:
- credencial: falta o token, falta o dataset ou falta tudo levanta `MetaNotConfiguredError`; lida a
  cada chamada, então trocar vale no próximo envio;
- modo de teste: só com `test_event_code` preenchido;
- chamada: URL do dataset, token e evento no corpo, código de teste só quando existe, timeout;
- resposta: corpo devolvido em caso de sucesso;
- erro: rede, timeout e corpo inválido, 5xx, 429 e códigos de limite são indisponibilidade; códigos
  190/102/10 e 200-299 são credencial; o resto é recusa; a indisponibilidade vence o código de
  credencial; a mensagem leva status, texto e `fbtrace_id`.
- escolha da chamada: em produção o envio vai por `requests.post` com URL, corpo e timeout certos e
  nunca pela resposta falsa; em teste é o contrário.

Fora deste arquivo: o que o serviço grava na planilha depois de cada erro (service).
"""

import json

import pytest
import requests

from maria_cacau import testing
from maria_cacau.backend.features.orders.subfeatures.conversion.errors import (
    MetaAuthError, MetaNotConfiguredError, MetaRejectedError,
    MetaUnavailableError)
from maria_cacau.backend.features.orders.subfeatures.conversion.meta import \
    repository as meta_repository
from maria_cacau.backend.features.orders.subfeatures.conversion.meta.repository import \
    MetaRepository
from maria_cacau.core.environment import DATA_DIR, AppEnvironment
from maria_cacau.core.storage import CacheStorage, SecurityStorage, StorageKey
from tests.mocks.meta import GraphResponse, PostSpy, graph_error

EVENT = {"event_name": "Purchase", "event_id": "26512-1"}


def configure(token: str | None = "token-1", settings: dict | None = None) -> None:
    if token is not None:
        SecurityStorage().save(token, StorageKey.META_ACCESS_TOKEN)
    if settings is not None:
        CacheStorage(DATA_DIR).save(settings, StorageKey.META_SETTINGS)


@pytest.fixture
def post(monkeypatch: pytest.MonkeyPatch) -> PostSpy:
    spy = PostSpy()
    monkeypatch.setattr(meta_repository, "_post", spy)
    return spy


class TestMetaRepositoryCredentials:
    @pytest.mark.parametrize(("token", "settings"), [
        (None, None),
        ("token-1", None),
        (None, {"dataset_id": "123"}),
        ("token-1", {}),
        ("token-1", {"dataset_id": ""}),
        ("token-1", {"test_event_code": "TEST1"}),
        ("", {"dataset_id": "123"}),
    ])
    def test_missing_piece_is_not_configured(self, token: str | None, settings: dict | None) -> None:
        """Sem token ou sem dataset o envio nem começa."""
        # Given
        configure(token, settings)

        # When / Then
        with pytest.raises(MetaNotConfiguredError):
            MetaRepository().ensure_configured()

    def test_complete_credentials_are_configured(self) -> None:
        """Token e dataset presentes bastam, com ou sem código de teste."""
        # Given
        configure("token-1", {"dataset_id": "123"})

        # When / Then
        MetaRepository().ensure_configured()

    def test_send_event_without_credentials_does_not_call_meta(self, post: PostSpy) -> None:
        """Sem credencial a chamada à Meta não acontece."""
        # Given
        repository = MetaRepository()

        # When / Then
        with pytest.raises(MetaNotConfiguredError):
            repository.send_event(EVENT)
        assert post.calls == []

    def test_credentials_are_read_on_every_call(self, post: PostSpy) -> None:
        """Trocar a credencial vale no próximo envio, sem reiniciar o repositório."""
        # Given
        repository = MetaRepository()
        configure("token-1", {"dataset_id": "111"})
        repository.send_event(EVENT)

        # When
        configure("token-2", {"dataset_id": "222"})
        repository.send_event(EVENT)

        # Then
        assert [(url, data["access_token"]) for url, data, _ in post.calls] == [
            ("https://graph.facebook.com/v26.0/111/events", "token-1"),
            ("https://graph.facebook.com/v26.0/222/events", "token-2"),
        ]


class TestMetaRepositoryTestMode:
    @pytest.mark.parametrize(("settings", "expected"), [
        (None, False),
        ({"dataset_id": "123"}, False),
        ({"dataset_id": "123", "test_event_code": ""}, False),
        ({"dataset_id": "123", "test_event_code": None}, False),
        ({"dataset_id": "123", "test_event_code": "TEST1"}, True),
        ({"dataset_id": "123", "test_event_code": "TEST2"}, True),
    ])
    def test_only_a_filled_code_is_test_mode(self, settings: dict | None, expected: bool) -> None:
        """Modo de teste liga com o código preenchido e só com ele."""
        # Given
        configure(None, settings)

        # When
        test_mode = MetaRepository().is_test_mode()

        # Then
        assert test_mode is expected


class TestMetaRepositorySendEvent:
    def test_posts_token_and_event_to_the_dataset(self, post: PostSpy) -> None:
        """A chamada leva o token e o evento (em lista JSON) ao endpoint do dataset."""
        # Given
        configure("token-1", {"dataset_id": "123"})

        # When
        MetaRepository().send_event(EVENT)

        # Then
        [(url, data, _)] = post.calls
        assert url == "https://graph.facebook.com/v26.0/123/events"
        assert data == {"access_token": "token-1", "data": json.dumps([EVENT])}

    @pytest.mark.parametrize("code", ["TEST1", "TEST2"])
    def test_test_event_code_goes_along(self, post: PostSpy, code: str) -> None:
        """Com o código de teste preenchido, o evento cai na área de teste."""
        # Given
        configure("token-1", {"dataset_id": "123", "test_event_code": code})

        # When
        MetaRepository().send_event(EVENT)

        # Then
        assert post.calls[0][1]["test_event_code"] == code

    @pytest.mark.parametrize("code", ["", None])
    def test_no_test_event_code_when_empty(self, post: PostSpy, code: str | None) -> None:
        """Código vazio não vai no corpo: o evento é de produção."""
        # Given
        configure("token-1", {"dataset_id": "123", "test_event_code": code})

        # When
        MetaRepository().send_event(EVENT)

        # Then
        assert "test_event_code" not in post.calls[0][1]

    @pytest.mark.parametrize(("kwargs", "expected"), [({}, 30.0), ({"timeout": 5.0}, 5.0)])
    def test_timeout(self, post: PostSpy, kwargs: dict, expected: float) -> None:
        """Timeout padrão de 30 s, ajustável por chamada."""
        # Given
        configure("token-1", {"dataset_id": "123"})

        # When
        MetaRepository().send_event(EVENT, **kwargs)

        # Then
        assert post.calls[0][2] == expected

    def test_returns_the_body_on_success(self, post: PostSpy) -> None:
        """Sucesso devolve o corpo da Meta (eventos recebidos e rastreio)."""
        # Given
        configure("token-1", {"dataset_id": "123"})
        post.outcome = GraphResponse(200, {"events_received": 1, "fbtrace_id": "ABC"})

        # When
        body = MetaRepository().send_event(EVENT)

        # Then
        assert body == {"events_received": 1, "fbtrace_id": "ABC"}


class TestMetaRepositoryErrors:
    @pytest.fixture(autouse=True)
    def _configured(self) -> None:
        configure("token-1", {"dataset_id": "123"})

    @pytest.mark.parametrize("failure", [
        requests.exceptions.ConnectionError("sem rede"),
        requests.exceptions.Timeout("lenta"),
        requests.exceptions.RequestException("outra"),
    ])
    def test_network_failure_is_unavailable(self, post: PostSpy, failure: Exception) -> None:
        """Rede fora ou lenta não é recusa da Meta: tentar de novo é seguro."""
        # Given
        post.outcome = failure

        # When / Then
        with pytest.raises(MetaUnavailableError) as raised:
            MetaRepository().send_event(EVENT)
        assert str(failure) in raised.value.dev_message

    def test_body_that_is_not_json_is_unavailable(self, post: PostSpy) -> None:
        """Resposta ilegível (página de erro de proxy, por exemplo) é indisponibilidade."""
        # Given
        post.outcome = GraphResponse(200, invalid_json=True)

        # When / Then
        with pytest.raises(MetaUnavailableError):
            MetaRepository().send_event(EVENT)

    @pytest.mark.parametrize(("status", "code"), [
        (500, None), (502, 100), (503, 1), (599, None), (429, None), (429, 100),
        (400, 4), (400, 17), (400, 32), (400, 613), (403, 4),
    ])
    def test_server_rate_limit_and_throttle_codes_are_unavailable(self, post: PostSpy, status: int, code: int | None) -> None:
        """5xx, 429 e os códigos de limite de requisição: o pedido não deve ficar `Negado`."""
        # Given
        post.outcome = graph_error(status, code)

        # When / Then
        with pytest.raises(MetaUnavailableError):
            MetaRepository().send_event(EVENT)

    @pytest.mark.parametrize(("status", "code"), [
        (500, 190), (429, 190), (503, 200), (500, 10),
    ])
    def test_unavailable_wins_over_credential_code(self, post: PostSpy, status: int, code: int) -> None:
        """Instabilidade da Meta com código de credencial não invalida a credencial."""
        # Given
        post.outcome = graph_error(status, code)

        # When / Then
        with pytest.raises(MetaUnavailableError):
            MetaRepository().send_event(EVENT)

    @pytest.mark.parametrize("code", [190, 102, 10, 200, 250, 299])
    def test_credential_codes(self, post: PostSpy, code: int) -> None:
        """190, 102, 10 e a faixa 200-299 (permissões) apontam a credencial."""
        # Given
        post.outcome = graph_error(400, code)

        # When / Then
        with pytest.raises(MetaAuthError):
            MetaRepository().send_event(EVENT)

    @pytest.mark.parametrize(("status", "code"), [
        (400, 100), (400, 199), (400, 300), (400, 0), (400, None), (404, 100), (422, 2635),
    ])
    def test_other_errors_are_rejection(self, post: PostSpy, status: int, code: int | None) -> None:
        """O que não é indisponibilidade nem credencial é recusa do evento."""
        # Given
        post.outcome = graph_error(status, code)

        # When / Then
        with pytest.raises(MetaRejectedError):
            MetaRepository().send_event(EVENT)

    @pytest.mark.parametrize(("status", "expected"), [(400, MetaRejectedError), (500, MetaUnavailableError)])
    def test_error_body_without_error_key(self, post: PostSpy, status: int, expected: type[Exception]) -> None:
        """Corpo de erro que não é um objeto com `error` cai pelo status."""
        # Given
        post.outcome = GraphResponse(status, ["algo"])

        # When / Then
        with pytest.raises(expected):
            MetaRepository().send_event(EVENT)

    def test_message_carries_status_text_and_trace_id(self, post: PostSpy) -> None:
        """O suporte da Meta rastreia o evento pelo `fbtrace_id`: ele chega na mensagem."""
        # Given
        post.outcome = graph_error(400, 100, message="Invalid parameter", fbtrace_id="AbC123")

        # When / Then
        with pytest.raises(MetaRejectedError) as raised:
            MetaRepository().send_event(EVENT)
        assert raised.value.dev_message.endswith("[400] Invalid parameter (fbtrace_id=AbC123)")


class TestMetaRepositoryPostChoice:
    @pytest.fixture
    def calls(self, monkeypatch: pytest.MonkeyPatch) -> dict[str, list]:
        recorded: dict[str, list] = {"real": [], "fake": []}

        def real_post(url: str, data: dict, timeout: float) -> GraphResponse:
            recorded["real"].append((url, data, timeout))
            return GraphResponse()

        def fake_post(url: str, data: dict, timeout: float) -> GraphResponse:
            recorded["fake"].append((url, data, timeout))
            return GraphResponse()

        monkeypatch.setattr(meta_repository.requests, "post", real_post)
        monkeypatch.setattr(testing, "fake_meta_post", fake_post)
        return recorded

    def test_production_posts_to_the_graph_api(
        self, monkeypatch: pytest.MonkeyPatch, calls: dict[str, list]
    ) -> None:
        """Em produção o evento sai por `requests.post`, para o dataset, com o token e o timeout pedidos."""
        # Given
        monkeypatch.setattr(meta_repository, "ENVIRONMENT", AppEnvironment.PROD)
        configure("token-1", {"dataset_id": "123"})

        # When
        MetaRepository().send_event(EVENT, timeout=7.0)

        # Then
        assert calls["fake"] == []
        assert len(calls["real"]) == 1
        url, data, timeout = calls["real"][0]
        assert url == "https://graph.facebook.com/v26.0/123/events"
        assert data == {"access_token": "token-1", "data": json.dumps([EVENT])}
        assert timeout == 7.0

    def test_test_environment_never_reaches_requests(
        self, monkeypatch: pytest.MonkeyPatch, calls: dict[str, list]
    ) -> None:
        """Em teste só a resposta falsa é chamada, com os mesmos argumentos."""
        # Given
        monkeypatch.setattr(meta_repository, "ENVIRONMENT", AppEnvironment.TEST)
        configure("token-1", {"dataset_id": "123"})

        # When
        MetaRepository().send_event(EVENT, timeout=7.0)

        # Then
        assert calls["real"] == []
        assert calls["fake"] == [(
            "https://graph.facebook.com/v26.0/123/events",
            {"access_token": "token-1", "data": json.dumps([EVENT])},
            7.0,
        )]
