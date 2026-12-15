"""Máscara de segredos do driver.

Cenários:
- nome de campo secreto (senha, token, chave privada, credencial, em qualquer caixa e separador) é reconhecido;
- campo comum não é mascarado;
- a máscara vale em qualquer nível de objetos e listas e não altera o original;
- texto com cabeçalho de chave privada é mascarado mesmo sob um nome comum;
- o corpo de `/auth` e de suas subrotas é mascarado inteiro, no pedido e na resposta;
- corpo de resposta que não é JSON volta como texto, e vazio como nada.
"""

import pytest

from tools.driver import masking
from tools.driver.masking import MASK


class TestSecretNames:
    @pytest.mark.parametrize(
        "name",
        ["password", "Senha", "access_token", "ACCESS-TOKEN", "private_key", "privateKey", "private_key_id",
         "client_secret", "credentials", "credencial", "Authorization", "Set-Cookie", "api_key", "certificate"],
    )
    def test_recognizes_secret_names(self, name: str):
        # When / Then
        assert masking.is_secret_name(name)

    @pytest.mark.parametrize("name", ["date", "dataset_id", "test_event_code", "product", "total", "user_message"])
    def test_ignores_plain_names(self, name: str):
        # When / Then
        assert not masking.is_secret_name(name)


class TestMaskValue:
    def test_masks_nested_secrets_without_touching_the_original(self):
        # Given
        original = {"meta": {"access_token": "abc", "dataset_id": "42"}, "items": [{"senha": "x", "n": 1}]}

        # When
        masked = masking.mask_value(original)

        # Then
        assert masked == {"meta": {"access_token": MASK, "dataset_id": "42"}, "items": [{"senha": MASK, "n": 1}]}
        assert original["meta"]["access_token"] == "abc"

    def test_masks_private_key_text_under_a_plain_name(self):
        # When
        masked = masking.mask_value({"note": "-----BEGIN PRIVATE KEY-----\nabc", "other": "fine"})

        # Then
        assert masked == {"note": MASK, "other": "fine"}

    def test_mapping_masks_secret_headers_and_params(self):
        # When
        masked = masking.mask_mapping({"Authorization": "Bearer x", "date": "13/12/2026"})

        # Then
        assert masked == {"Authorization": MASK, "date": "13/12/2026"}
        assert masking.mask_mapping(None) == {}


class TestWholeBody:
    @pytest.mark.parametrize("path", ["/auth", "/auth/google"])
    def test_auth_body_is_hidden_entirely(self, path: str):
        # When / Then
        assert masking.mask_body(path, {"anything": "visible"}) == MASK
        assert masking.mask_raw(path, b'{"ok": true}') == (MASK, False)

    def test_similar_prefix_is_not_auth(self):
        # When / Then
        assert masking.mask_body("/authors", {"a": 1}) == {"a": 1}

    def test_missing_body_stays_missing(self):
        # When / Then
        assert masking.mask_body("/auth", None) is None


class TestMaskRaw:
    def test_json_is_decoded_and_masked(self):
        # When
        value, is_json = masking.mask_raw("/x", b'{"token": "t", "n": 2}')

        # Then
        assert (value, is_json) == ({"token": MASK, "n": 2}, True)

    def test_text_is_returned_as_text_and_empty_as_nothing(self):
        # When / Then
        assert masking.mask_raw("/x", b"plain") == ("plain", False)
        assert masking.mask_raw("/x", b"") == (None, False)
        assert masking.mask_raw("/x", b"-----BEGIN KEY-----") == (MASK, False)
