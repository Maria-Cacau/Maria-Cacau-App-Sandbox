"""Eventos observáveis da feature de atualização."""

from enum import Enum


class FeatureEvents(Enum):
    VERSION_FOUND    = "Versão nova encontrada"
    DOWNLOADED       = "Atualização baixada"
    CHECK_FAILED     = "Falha ao verificar atualização"
    DOWNLOAD_FAILED  = "Falha no download da atualização"
    FILE_REJECTED    = "Arquivo da atualização recusado"
    INSTALL_STARTED  = "Instalação da atualização iniciada"
    INSTALL_FAILED   = "Falha na instalação da atualização"
    INSTALL_NOT_APPLIED = "Instalador aberto, mas a atualização não foi aplicada"
    INSTALL_APPLIED  = "Atualização instalada"
