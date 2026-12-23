"""Meta no modo real: nada é enviado e o token nem é lido.

Cenários:
- conferir a configuração, enviar o evento e ler a credencial são recusados com mensagem clara;
- nenhum desses caminhos lê o token do storage nem chama a Meta;
- pela rota do backend o envio responde 403 com o erro do modo real, sem tocar na planilha nem na Meta.
"""

import pytest
from maria_cacau_backend._server import _app
from maria_cacau_backend.data_source import data_source
from maria_cacau_backend.features.orders.subfeatures.conversion.meta import (
    MetaRepository,
)
from maria_cacau_backend.testing import received_meta_events

from maria_cacau.core.storage import SecurityStorage
from tools.driver import real_meta
from tools.driver.patching import Patches
from tools.driver.real_errors import MetaSendRefusedError


@pytest.fixture
def token_reads(monkeypatch: pytest.MonkeyPatch, patches: Patches) -> list[str]:
    reads: list[str] = []
    monkeypatch.setattr(SecurityStorage, "retrieve", lambda self, key: reads.append(key))
    real_meta.install(patches)
    return reads


class TestRealMeta:
    @pytest.mark.parametrize("call", [
        lambda repository: repository.ensure_configured(),
        lambda repository: repository.send_event({"event_name": "Purchase"}),
        lambda repository: repository._credentials(),
    ])
    def test_every_path_to_the_meta_is_refused_without_reading_the_token(self, token_reads: list[str], call):
        # Given
        repository = MetaRepository()

        # When
        with pytest.raises(MetaSendRefusedError) as refused:
            call(repository)

        # Then
        assert "Meta" in refused.value.user_message and "desligado" in refused.value.user_message
        assert token_reads == [] and received_meta_events() == []

    def test_the_conversion_route_answers_403_before_touching_the_sheet(self, token_reads: list[str], monkeypatch: pytest.MonkeyPatch):
        # Given
        monkeypatch.setattr(data_source, "is_ready", lambda: True)
        monkeypatch.setattr(data_source, "fetch_order_by_number", lambda number: pytest.fail("a planilha foi lida"))

        # When
        response = _app.test_client().put("/orders/90001/conversion")

        # Then
        assert response.status_code == 403
        assert response.get_json()["code"] == "RD02"
        assert "desligado" in response.get_json()["user_message"]
        assert token_reads == [] and received_meta_events() == []
