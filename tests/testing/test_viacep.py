"""Dublê do ViaCEP de `maria_cacau_backend.testing`: resposta de exemplo, falhas programadas e limpeza.

Cenários:
- sem nada programado, a resposta é 200 com o endereço de exemplo (13 chaves do ViaCEP real);
- `viacep_response`: status e corpo dados; corpo vazio `{}` é respeitado; corpo com `.json()` que levanta
  `ValueError` simula corpo ilegível;
- falhas programadas valem uma chamada cada, na ordem; exceção é levantada, resposta é devolvida;
- `reset_viacep_get` descarta o que sobrou e diz quantas eram.

Fora deste arquivo: o que o back faz com cada resposta (repository).
"""

import pytest
import requests

from maria_cacau_backend.testing import (
    fail_next_viacep_get,
    fake_viacep_get,
    reset_viacep_get,
    viacep_response,
)

EXAMPLE_KEYS = {
    "cep",
    "logradouro",
    "complemento",
    "unidade",
    "bairro",
    "localidade",
    "uf",
    "estado",
    "regiao",
    "ibge",
    "gia",
    "ddd",
    "siafi",
}


@pytest.fixture(autouse=True)
def clean_faults():
    reset_viacep_get()
    yield
    reset_viacep_get()


class _BadBody:
    def json(self) -> object:
        raise ValueError("Expecting value")


class TestFakeViaCepGet:
    def test_default_is_the_example_address(self) -> None:
        """Sem falha programada: 200 com o endereço da Praça da Sé."""
        # When
        response = fake_viacep_get(
            "https://viacep.com.br/ws/01001000/json/", timeout=(5, 5)
        )

        # Then
        body = response.json()
        assert response.status_code == 200
        assert set(body) == EXAMPLE_KEYS
        assert (body["cep"], body["logradouro"], body["localidade"], body["uf"]) == (
            "01001-000",
            "Praça da Sé",
            "São Paulo",
            "SP",
        )

    def test_default_body_is_not_shared_between_calls(self) -> None:
        """Mexer no corpo de uma resposta não muda a seguinte."""
        # Given
        first = fake_viacep_get("u").json()
        first["uf"] = "RJ"

        # When
        second = fake_viacep_get("u").json()

        # Then
        assert second["uf"] == "SP"

    def test_scheduled_exception_is_raised_once(self) -> None:
        """A exceção sai na próxima chamada; a seguinte volta ao exemplo."""
        # Given
        fail_next_viacep_get(requests.exceptions.ConnectionError("caiu"))

        # When
        with pytest.raises(requests.exceptions.ConnectionError):
            fake_viacep_get("u")
        after = fake_viacep_get("u")

        # Then
        assert after.status_code == 200

    def test_scheduled_response_is_returned_once(self) -> None:
        """A resposta programada sai na próxima chamada; a seguinte volta ao exemplo."""
        # Given
        fail_next_viacep_get(viacep_response(503, {"x": 1}))

        # When
        first = fake_viacep_get("u")
        second = fake_viacep_get("u")

        # Then
        assert (first.status_code, first.json()) == (503, {"x": 1})
        assert second.status_code == 200

    def test_scheduled_outcomes_go_in_order(self) -> None:
        """Duas programadas: a primeira chamada recebe a primeira."""
        # Given
        fail_next_viacep_get(viacep_response(429, {}))
        fail_next_viacep_get(viacep_response(500, {}))

        # When
        codes = [fake_viacep_get("u").status_code for _ in range(3)]

        # Then
        assert codes == [429, 500, 200]

    def test_empty_body_is_kept(self) -> None:
        """`{}` é um corpo, não "sem corpo": não vira o exemplo."""
        # Given
        fail_next_viacep_get(viacep_response(200, {}))

        # When
        body = fake_viacep_get("u").json()

        # Then
        assert body == {}

    def test_body_that_raises_on_json(self) -> None:
        """Corpo ilegível levanta `ValueError` ao ler o JSON, como o requests real."""
        # Given
        fail_next_viacep_get(viacep_response(200, _BadBody()))

        # When / Then
        with pytest.raises(ValueError):
            fake_viacep_get("u").json()

    @pytest.mark.parametrize(
        ("status", "ok"), [(200, True), (399, True), (400, False), (503, False)]
    )
    def test_ok_follows_the_status(self, status: int, ok: bool) -> None:
        """`ok` é verdadeiro até 399, como no requests."""
        # When
        response = viacep_response(status)

        # Then
        assert response.ok is ok


class TestResetViaCepGet:
    def test_reset_drops_pending_and_counts_them(self) -> None:
        """Devolve quantas sobravam e a próxima chamada já é a normal."""
        # Given
        fail_next_viacep_get(RuntimeError("a"))
        fail_next_viacep_get(viacep_response(500))

        # When
        dropped = reset_viacep_get()

        # Then
        assert (dropped, reset_viacep_get()) == (2, 0)
        assert fake_viacep_get("u").status_code == 200
