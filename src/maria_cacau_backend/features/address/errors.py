"""Erros da consulta de CEP.

`CP*` — CEP inválido, inexistente ou consulta indisponível.
"""

from ...errors import BackendError


class AddressError(BackendError):
    def __init__(self, detail: str = "") -> None:
        if detail:
            self.dev_message = f"{self.dev_message} {detail}"
        super().__init__(self.dev_message)


class InvalidZipError(AddressError):
    code = "CP01"
    user_message = "CEP inválido. Confira os 8 dígitos."
    dev_message = "Zip code must have exactly 8 digits."
    http_status = 422


class ZipNotFoundError(AddressError):
    code = "CP02"
    user_message = "CEP não encontrado."
    dev_message = "ViaCEP has no address for this zip code."
    http_status = 404


class ZipLookupUnavailableError(AddressError):
    code = "CP03"
    user_message = "Não foi possível consultar o CEP agora. Preencha o endereço à mão ou tente de novo."
    dev_message = "ViaCEP unreachable, timed out or returned an unexpected response:"
    http_status = 502
