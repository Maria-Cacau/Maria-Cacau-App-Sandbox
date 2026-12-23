"""Eventos de observabilidade do mapeamento de pedidos."""

from enum import Enum


class MapperEvent(Enum):
    PRODUCTS_NOTE_IGNORED = "PRODUCTS_NOTE_IGNORED"  # extra: ignored= (só a contagem; o texto é dado do cliente)
