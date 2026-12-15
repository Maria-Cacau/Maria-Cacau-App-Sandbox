"""Pedidos de teste: o mesmo pedido válido do lado do backend (dict da planilha) e da tela."""

from maria_cacau.backend.data_source import PaymentCols, SheetCols
from maria_cacau.features.home.sub_features.meta_conversion.domain.models import \
    ConversionOrderModel


def sheet_order(payment_date: str = "05/03/2031", **cells: str) -> dict[str, str]:
    """Mock: pedido do backend pronto para enviar; `cells` sobrepõe colunas pelo nome da coluna."""
    return {
        SheetCols.CUSTOMER_PHONE: "11 90000-0001",
        SheetCols.CUSTOMER_EMAIL: "cliente@example.com",
        SheetCols.TOTAL:          "25,00",
        PaymentCols.DATE.slot(1):  payment_date,
        **cells,
    }


def conversion_order(**fields: object) -> ConversionOrderModel:
    """Mock: pedido da tela pronto para enviar; `fields` sobrepõe campos do model."""
    values = {
        "number": "91001,0", "customer_name": "Cliente Um", "customer_phone": "11 90000-0001",
        "customer_email": "cliente@example.com", "total": 25.0,
        "first_payment_date": "05/03/2031", "zip_code": None, "city": None,
        "meta_status": None, "meta_sent_at": None,
    }
    return ConversionOrderModel(**{**values, **fields})
