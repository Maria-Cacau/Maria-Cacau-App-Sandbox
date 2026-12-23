"""Models da tela de Configurações: planilhas conectadas e certificado de acesso."""

from dataclasses import dataclass
from enum import Enum, auto

from maria_cacau.features.sheets.domain.models import SheetModel


class LinkCheck(Enum):
    INVALID  = auto()  # não tem `/spreadsheets/d/<id>`
    EXISTING = auto()  # a planilha já está salva
    NEW      = auto()


@dataclass(frozen=True)
class LinkCheckModel:
    """`sheet` só vem preenchido quando o link já está salvo."""

    result: LinkCheck
    sheet:  SheetModel | None = None


@dataclass(frozen=True)
class SheetRowModel:
    sheet_id: str
    name:     str
    active:   bool


@dataclass(frozen=True)
class CertificateRowModel:
    """`mono` pede a fonte de números, usada em e-mail e nome de arquivo."""

    label: str
    value: str
    mono:  bool = False


@dataclass(frozen=True)
class CertificateModel:
    configured: bool
    rows:       list[CertificateRowModel]


@dataclass(frozen=True)
class SettingsScreenModel:
    """Tela pronta para exibição: a view não decide regra nenhuma, só desenha o que está aqui."""

    sheets:      list[SheetRowModel]
    certificate: CertificateModel
