"""Caso de uso: buscar um pedido, montar o que a tela exibe e enviá-lo como conversão para a Meta."""

from datetime import date, datetime
from zoneinfo import ZoneInfo

from maria_cacau.assets import strings
from maria_cacau.core import session
from maria_cacau.core.helpers import format_brl
from maria_cacau.features.auth.data import AuthRepository

from ..data import MetaConversionRepository
from .models import (
    WINDOW_DAYS,
    ConversionNoticeModel,
    ConversionOrderModel,
    ConversionRowModel,
    ConversionScreenModel,
    ConversionState,
    MetaStatus,
    NoticeLevel,
)

# Mesmo fuso do backend: a janela de 7 dias é contada no horário da loja, não no da máquina.
_TIMEZONE = ZoneInfo("America/Sao_Paulo")
_DATE_FORMAT = "%d/%m/%y"


class MetaConversionUseCase:
    def __init__(self) -> None:
        self.repository = MetaConversionRepository()
        self._auth      = AuthRepository()

    def connect(self) -> None:
        """Envia a credencial da Meta ao backend, uma vez por sessão."""
        if not session.is_meta_connected:
            session.is_meta_connected = self._auth.connect_meta()

    def get_order(self, number: str) -> ConversionScreenModel:
        order = self.repository.get_order(number)
        return _build_screen(order, datetime.now(_TIMEZONE).date())

    def send(self, number: str) -> str:
        """Envia a conversão e devolve a data do envio, já formatada."""
        self.connect()
        self.repository.send(number)
        return datetime.now(_TIMEZONE).strftime(_DATE_FORMAT)


def _build_screen(order: ConversionOrderModel, today: date) -> ConversionScreenModel:
    state = order.state(today)
    missing = _missing_fields(order)
    notice = _notice(order, state, missing)
    can_send = state is ConversionState.READY
    return ConversionScreenModel(
        number=order.number,
        notice=notice,
        order_rows=_order_rows(order),
        data_rows=_data_rows(order),
        note=_note(missing) if can_send and missing else None,
        can_send=can_send,
    )


def _notice(
    order: ConversionOrderModel, state: ConversionState, missing: list[str]
) -> ConversionNoticeModel:
    match state:
        case ConversionState.HANDLED:
            return ConversionNoticeModel(NoticeLevel.ERROR, _handled_text(order))
        case ConversionState.OUTSIDE_WINDOW:
            text = strings.META_OUTSIDE_WINDOW.format(
                date=_payment_label(order), days=WINDOW_DAYS
            )
            return ConversionNoticeModel(NoticeLevel.ERROR, text)
        case ConversionState.MISSING_DATA:
            text = (
                strings.META_NO_CONTACT
                if not (order.customer_phone or order.customer_email)
                else strings.META_NO_PAYMENT_DATE
            )
            return ConversionNoticeModel(NoticeLevel.ERROR, text)
    if missing:
        return ConversionNoticeModel(NoticeLevel.WARNING, strings.META_READY_INCOMPLETE)
    return ConversionNoticeModel(NoticeLevel.SUCCESS, strings.META_READY)


def _handled_text(order: ConversionOrderModel) -> str:
    if order.meta_status == MetaStatus.REJECTED:
        return strings.META_REJECTED
    if order.meta_status == MetaStatus.IGNORED:
        return strings.META_IGNORED
    if order.meta_sent_at:
        return strings.META_ALREADY_SENT.format(date=order.meta_sent_at)
    return strings.META_ALREADY_SENT_NO_DATE


def _missing_fields(order: ConversionOrderModel) -> list[str]:
    checks = (
        (order.customer_email, strings.META_MISSING_EMAIL),
        (order.zip_code, strings.META_MISSING_ZIP),
        (order.city, strings.META_MISSING_CITY),
        (order.has_last_name, strings.META_MISSING_LAST_NAME),
    )
    return [name for present, name in checks if not present]


def _note(missing: list[str]) -> str:
    items = [f"sem {name}" for name in missing]
    joined = items[0] if len(items) == 1 else f"{', '.join(items[:-1])} e {items[-1]}"
    return strings.META_MISSING_NOTE.format(missing=joined[0].upper() + joined[1:])


def _payment_label(order: ConversionOrderModel) -> str:
    payment_day = order.payment_day()
    return payment_day.strftime(_DATE_FORMAT) if payment_day else strings.LBL_NAO_INFORMADO


def _order_rows(order: ConversionOrderModel) -> list[ConversionRowModel]:
    return [
        ConversionRowModel(strings.DLG_META_CAMPO_PEDIDO, order.number, mono=True),
        ConversionRowModel(strings.DLG_META_CAMPO_CLIENTE, order.customer_name),
        ConversionRowModel(strings.DLG_META_CAMPO_VALOR, format_brl(order.total), mono=True),
        ConversionRowModel(strings.DLG_META_CAMPO_PAGAMENTO, _payment_label(order), mono=True),
    ]


def _data_rows(order: ConversionOrderModel) -> list[ConversionRowModel]:
    missing = strings.LBL_NAO_INFORMADO
    return [
        _data_row(strings.DLG_META_CAMPO_TELEFONE, order.customer_phone, missing, mono=True, show=True),
        _data_row(strings.DLG_META_CAMPO_EMAIL, order.customer_email, missing, show=True),
        ConversionRowModel(
            strings.DLG_META_CAMPO_NOME,
            "" if order.has_last_name else strings.META_NO_LAST_NAME,
            ok=order.has_last_name,
        ),
        _data_row(strings.DLG_META_CAMPO_CEP, order.zip_code, missing),
        _data_row(strings.DLG_META_CAMPO_CIDADE, order.city, missing),
    ]


def _data_row(
    label: str, value: str | None, missing: str, *, mono: bool = False, show: bool = False
) -> ConversionRowModel:
    if not value:
        return ConversionRowModel(label, missing, ok=False)
    return ConversionRowModel(label, value if show else "", mono=mono, ok=True)
