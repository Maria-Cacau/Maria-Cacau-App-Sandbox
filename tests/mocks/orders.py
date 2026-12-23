"""Pedidos de teste: o pedido válido da tela de conversão."""

from maria_cacau.features.home.sub_features.meta_conversion.domain.models import (
    ConversionOrderModel,
)


def conversion_order(**fields: object) -> ConversionOrderModel:
    """Mock: pedido da tela pronto para enviar; `fields` sobrepõe campos do model."""
    values = {
        "number": "91001,0", "customer_name": "Cliente Um", "customer_phone": "11 90000-0001",
        "customer_email": "cliente@example.com", "total": 25.0,
        "first_payment_date": "05/03/2031", "zip_code": None, "city": None,
        "meta_status": None, "meta_sent_at": None,
    }
    return ConversionOrderModel(**{**values, **fields})
