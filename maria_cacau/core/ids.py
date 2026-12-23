"""Identificadores estáveis dos componentes, usados para localizá-los nos testes de interface."""

from enum import StrEnum


class ProductsId(StrEnum):
    DATE_START = "products.date_start"
    DATE_END = "products.date_end"
    QUERY = "products.query"
    CLEAR = "products.clear"
    EMPTY_STATE = "products.empty_state"
    STAT_ORDERS = "products.stat_orders"
    STAT_ITEMS = "products.stat_items"
    STAT_UNIQUE = "products.stat_unique"
    TABLE = "products.table"
    COPY = "products.copy"
    SAVE = "products.save"
    TABS = "products.tabs"
    DAY = "products.day"
    ORDER = "products.order"


class ProductsTab(StrEnum):
    PERIOD = "period"
    DAY = "day"
    ORDER = "order"


class DeliveriesId(StrEnum):
    DATE = "deliveries.date"
    QUERY = "deliveries.query"
    CLEAR = "deliveries.clear"
    COPY = "deliveries.copy"
    SAVE = "deliveries.save"
    EMPTY_STATE = "deliveries.empty_state"
    STAT_TOTAL = "deliveries.stat_total"
    STAT_PENDENT = "deliveries.stat_pendent"
    STAT_CARRIERS = "deliveries.stat_carriers"
    CHART = "deliveries.chart"
    TABLE = "deliveries.table"
    NO_PENDENT = "deliveries.no_pendent"


class MetaId(StrEnum):
    NUMBER = "meta.number"
    SEARCH = "meta.search"
    EMPTY_STATE = "meta.empty_state"
    NOTICE = "meta.notice"
    ORDER = "meta.order"
    DATA = "meta.data"
    NOTE = "meta.note"
    SEND = "meta.send"


class SidebarId(StrEnum):
    ROOT = "sidebar"


class SettingsId(StrEnum):
    CONNECT = "settings.connect"
    CONNECT_FORM = "settings.connect_form"
    LINK = "settings.link"
    NAME = "settings.name"
    CONNECT_SAVE = "settings.connect_save"
    CONNECT_CANCEL = "settings.connect_cancel"
    EXISTS_NOTICE = "settings.exists_notice"
    EXISTS_RENAME = "settings.exists_rename"
    RENAME_FORM = "settings.rename_form"
    NEW_NAME = "settings.new_name"
    RENAME_SAVE = "settings.rename_save"
    RENAME_CANCEL = "settings.rename_cancel"
    TABLE = "settings.table"
    SHEETS_EMPTY = "settings.sheets_empty"
    SHEET_USE = "settings.sheet_use"
    SHEET_RENAME = "settings.sheet_rename"
    SHEET_REMOVE = "settings.sheet_remove"
    CERT_CARD = "settings.cert_card"
    CERT_DETAILS = "settings.cert_details"
    CERT_SELECT = "settings.cert_select"
    CERT_CLEAR = "settings.cert_clear"
    CERT_EMPTY = "settings.cert_empty"
    CERT_PICK = "settings.cert_pick"
    HELP_DOCUMENTATION = "settings.help_documentation"
    HELP_REPORT_PROBLEM = "settings.help_report_problem"
    ABOUT_DETAILS = "settings.about_details"


class StatusBarId(StrEnum):
    ROOT = "status_bar"


class UpdatesId(StrEnum):
    FOOTER = "updates.footer"
    FOOTER_DOWNLOAD = "updates.footer_download"
    FOOTER_INSTALL = "updates.footer_install"
    FOOTER_PROGRESS = "updates.footer_progress"
    FOOTER_CANCEL = "updates.footer_cancel"
    FOOTER_RETRY = "updates.footer_retry"
    DIALOG_AVAILABLE = "updates.dialog_available"
    DIALOG_READY = "updates.dialog_ready"
    DIALOG_WAITING = "updates.dialog_waiting"
    DIALOG_INSTALLING = "updates.dialog_installing"
    SECTION = "updates.section"
    DETAILS = "updates.details"
    CHECK = "updates.check"
    NOTICE = "updates.notice"
    NOTICE_ACTION = "updates.notice_action"
