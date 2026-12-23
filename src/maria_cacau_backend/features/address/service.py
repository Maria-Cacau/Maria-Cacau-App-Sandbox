"""Consulta de CEP: valida, normaliza, consulta o ViaCEP e monta o endereço."""

import re
from dataclasses import asdict
from typing import Any

from ...utils.address import normalize_zip
from .errors import InvalidZipError
from .models import ZipAddress
from .repository import ViaCepRepository

_ALLOWED = re.compile(r"[0-9.\- ]*")


def _text(body: dict[str, Any], key: str) -> str:
    value = body.get(key)
    return "" if value is None else str(value)


class AddressService:
    def __init__(self) -> None:
        self._repo = ViaCepRepository()

    def lookup(self, raw: str) -> ZipAddress:
        if not _ALLOWED.fullmatch(raw):
            raise InvalidZipError()
        digits = normalize_zip(raw)
        if len(digits) != 8:
            raise InvalidZipError()

        body = self._repo.fetch(digits)
        return ZipAddress(
            zip=digits,
            street=_text(body, "logradouro"),
            complement=_text(body, "complemento"),
            unit=_text(body, "unidade"),
            neighborhood=_text(body, "bairro"),
            city=_text(body, "localidade"),
            state=_text(body, "uf"),
            state_name=_text(body, "estado"),
            region=_text(body, "regiao"),
            ibge_code=_text(body, "ibge"),
            area_code=_text(body, "ddd"),
        )


class AddressMapper:
    @staticmethod
    def to_response(address: ZipAddress) -> dict[str, str]:
        return asdict(address)
