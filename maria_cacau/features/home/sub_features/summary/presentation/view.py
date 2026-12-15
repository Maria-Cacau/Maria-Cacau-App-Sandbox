# As telas de Entregas e de Produtos têm a mesma estrutura; extrair a parte comum fica para depois da v6.
# pylint: disable=duplicate-code
"""View da feature Summary: resumo de produtos por período."""

from datetime import date, timedelta

from mc_designsystem.components import (DSBadge, DSBarChart, DSBarChartItem,
                                        DSBarChartStyle, DSButton,
                                        DSButtonState, DSButtonType,
                                        DSButtonWidth, DSCellKind, DSContainer,
                                        DSDateInput, DSEmptyState, DSImage,
                                        DSInputGroup, DSLabel, DSOption,
                                        DSPalette, DSScrollArea,
                                        DSSectionHeader, DSSizeMode,
                                        DSStatCard, DSTable, DSTableColumn,
                                        DSTabs)
from mc_designsystem.helpers import DSIdentifierPart, ds_part_name
from mc_designsystem.tokens import (LAYOUT, DSIcon, DSLabelStyle, DSStatusType,
                                    qss_color)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (QHBoxLayout, QSizePolicy, QStackedWidget,
                             QVBoxLayout, QWidget)

from maria_cacau.assets import strings
from maria_cacau.core.ids import ProductsId, ProductsTab

from ..domain.models import (DayModel, OrderModel, ProductRowModel,
                             ProductsSummaryModel)

_DATE_FORMAT = "%d/%m/%Y"
_GROUP_HEADER_NAME = "summaryGroupHeader"
_QUANTITY_WIDTH = 96
_TAB_PERIOD = ProductsTab.PERIOD
_TAB_DAY = ProductsTab.DAY
_TAB_ORDER = ProductsTab.ORDER
_TABS = (_TAB_PERIOD, _TAB_DAY, _TAB_ORDER)
_CHART_COLOR = QColor("#CF7347")


class SummaryView(QWidget):
    generate_report = pyqtSignal()
    clear_report    = pyqtSignal()
    copy_report     = pyqtSignal()
    save_report     = pyqtSignal()

    def __init__(self) -> None:
        super().__init__()
        self._palette = DSPalette()
        self._setup_ui()

    ## MARK: - Life Cycle

    def _setup_ui(self) -> None:
        self._setup_components()
        self._setup_layout()
        self._setup_actions()
        self._update_buttons_state(False)
        self._show_result(False)

    def _setup_components(self) -> None:
        # Input group (filtro)
        week_start, week_end = _current_week()
        self._date_start = DSDateInput(
            strings.PRODUCTS_DATE_START, week_start, identifier=ProductsId.DATE_START
        )
        self._date_end   = DSDateInput(
            strings.PRODUCTS_DATE_END, week_end, identifier=ProductsId.DATE_END
        )

        self._but_query = DSButton(
            strings.PRODUCTS_QUERY,
            DSButtonType.PRIMARY,
            image=DSImage.from_icon(DSIcon.SEARCH),
            identifier=ProductsId.QUERY,
        )

        self._but_clear = DSButton(
            strings.PRODUCTS_CLEAR, DSButtonType.SECONDARY, identifier=ProductsId.CLEAR
        )

        self._but_save = DSButton(
            strings.BTN_SALVAR,
            DSButtonType.SECONDARY,
            image=DSImage.from_icon(DSIcon.SAVE),
            identifier=ProductsId.SAVE,
        )

        self._but_copy = DSButton(
            strings.BTN_COPIAR,
            DSButtonType.SECONDARY,
            DSButtonWidth.AUTO,
            image=DSImage.from_icon(DSIcon.COPY),
            identifier=ProductsId.COPY,
        )

        self._filters = DSInputGroup(
            inputs=[self._date_start, self._date_end],
            actions=[self._but_query, self._but_clear],
            trailing=[self._but_save],
        )
        self._filters.set_submit_action(self._but_query)

        # Estado vazio
        self._empty_state = DSEmptyState(
            strings.PRODUCTS_EMPTY,
            image=DSImage.from_icon(DSIcon.MONITOR),
            identifier=ProductsId.EMPTY_STATE,
        )

        # Stat cards
        self._stat_orders = DSStatCard(
            strings.PRODUCTS_STAT_ORDERS,
            "0",
            strings.PRODUCTS_STAT_ORDERS_SUB,
            identifier=ProductsId.STAT_ORDERS,
        )
        self._stat_items = DSStatCard(
            strings.PRODUCTS_STAT_ITEMS,
            "0",
            strings.PRODUCTS_STAT_ITEMS_SUB,
            accent=DSStatusType.SUCCESS.color,
            identifier=ProductsId.STAT_ITEMS,
        )
        self._stat_unique = DSStatCard(
            strings.PRODUCTS_STAT_UNIQUE,
            "0",
            strings.PRODUCTS_STAT_UNIQUE_SUB,
            accent=DSStatusType.INFO.color,
            identifier=ProductsId.STAT_UNIQUE,
        )

        # Cabeçalho da seção
        self._section = DSSectionHeader(strings.PRODUCTS_SECTION_ALL)
        self._section.add_action(self._but_copy)

        # Abas do resultado
        self._tabs = DSTabs(
            [
                DSOption(_TAB_PERIOD, strings.PRODUCTS_TAB_PERIOD),
                DSOption(_TAB_DAY, strings.PRODUCTS_TAB_DAY),
                DSOption(_TAB_ORDER, strings.PRODUCTS_TAB_ORDER),
            ],
            current=_TAB_PERIOD,
            identifier=ProductsId.TABS,
        )

        # Tabela do período
        self._table = DSTable([
            DSTableColumn(strings.PRODUCTS_COLUMN_PRODUCT, stretch=True),
            DSTableColumn(
                strings.PRODUCTS_COLUMN_TOTAL,
                kind=DSCellKind.NUMBER,
                align=Qt.AlignmentFlag.AlignRight,
                width=160,
            ),
        ], identifier=ProductsId.TABLE)

        # Gráfico de produtos
        self._chart_panel = DSContainer(shadow=False)
        self._chart_layout = QVBoxLayout(self._chart_panel)
        self._chart_layout.setContentsMargins(*[self._chart_panel.padding] * 4)
        self._chart = DSBarChart(
            color=_CHART_COLOR, style=DSBarChartStyle.SQUARE, height_mode=DSSizeMode.FIT
        )
        self._chart_layout.addWidget(self._chart)

        # Páginas por dia e por pedido
        self._days_layout = _make_groups_layout()
        self._orders_layout = _make_groups_layout()

        self._pages = QStackedWidget()
        self._pages.addWidget(self._make_period_page())
        self._pages.addWidget(_make_groups_page(self._days_layout))
        self._pages.addWidget(_make_groups_page(self._orders_layout))

    def _setup_layout(self) -> None:
        self._result = QWidget()
        stats = QHBoxLayout()
        stats.setSpacing(LAYOUT.space16)
        for card in (self._stat_orders, self._stat_items, self._stat_unique):
            stats.addWidget(card)

        result_layout = QVBoxLayout(self._result)
        result_layout.setContentsMargins(0, 0, 0, 0)
        result_layout.setSpacing(LAYOUT.space16)
        result_layout.addLayout(stats)
        result_layout.addWidget(self._section)
        result_layout.addWidget(self._tabs)
        result_layout.addWidget(self._pages)

        content = QWidget()

        layout = QVBoxLayout(content)
        layout.setContentsMargins(
            LAYOUT.space32, LAYOUT.space24, LAYOUT.space32, LAYOUT.space24
        )
        layout.setSpacing(LAYOUT.space20)
        layout.addLayout(self._make_header())
        layout.addWidget(self._filters)
        layout.addWidget(self._empty_state)
        layout.addWidget(self._result)
        layout.addStretch(1)

        scroll = DSScrollArea(content)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(scroll)

    def _setup_actions(self) -> None:
        self._but_query.set_action(self.generate_report.emit)
        self._but_clear.set_action(self.clear_report.emit)
        self._but_save.set_action(self.save_report.emit)
        self._but_copy.set_action(self.copy_report.emit)
        self._tabs.current_changed.connect(self._on_tab_changed)

    def _make_period_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(LAYOUT.space16)
        layout.addWidget(self._table)
        layout.addWidget(self._chart_panel)
        return page

    def _make_header(self) -> QVBoxLayout:
        header = QVBoxLayout()
        header.setSpacing(LAYOUT.space4)
        header.addWidget(DSLabel(strings.PRODUCTS_TITLE, DSLabelStyle.title))
        header.addWidget(DSLabel(strings.PRODUCTS_SUBTITLE, DSLabelStyle.body_muted))
        return header

    ## MARK: - Private

    def _update_buttons_state(self, enabled: bool) -> None:
        state = DSButtonState.DEFAULT if enabled else DSButtonState.DISABLED
        self._but_copy.update_state(state)
        self._but_save.update_state(state)

    def _show_result(self, visible: bool) -> None:
        self._result.setVisible(visible)
        self._empty_state.setVisible(not visible)

    def _on_tab_changed(self, key: str) -> None:
        self._show_page(_TABS.index(key))

    def _reset_tab(self) -> None:
        self._tabs.set_current(_TAB_PERIOD)
        self._show_page(0)

    def _show_page(self, index: int) -> None:
        for i in range(self._pages.count()):
            vertical = QSizePolicy.Policy.Preferred if i == index else QSizePolicy.Policy.Ignored
            self._pages.widget(i).setSizePolicy(QSizePolicy.Policy.Preferred, vertical)
        self._pages.setCurrentIndex(index)

    def _set_chart(self, data: ProductsSummaryModel) -> None:
        self._chart.maximum = data.stats.items
        self._chart.set_items(
            [DSBarChartItem(p.name, p.quantity, p.total_label) for p in data.chart_products]
        )
        self._chart_panel.setVisible(bool(data.products))

    def _fill_groups(self, layout: QVBoxLayout, groups: list[QWidget]) -> None:
        while layout.count():
            widget = layout.takeAt(0).widget()
            if widget:
                widget.hide()
                widget.deleteLater()
        for group in groups:
            layout.addWidget(group)
        layout.addStretch(1)

    ## MARK: - Public

    def get_date_range(self) -> tuple[str, str]:
        return (
            self._date_start.date.strftime(_DATE_FORMAT),
            self._date_end.date.strftime(_DATE_FORMAT),
        )

    def update_data(self, data: ProductsSummaryModel) -> None:
        stats = data.stats
        self._stat_orders.set_value(stats.orders_label, strings.PRODUCTS_STAT_ORDERS_SUB)
        self._stat_items.set_value(stats.items_label, strings.PRODUCTS_STAT_ITEMS_SUB)
        self._stat_unique.set_value(stats.unique_products_label, strings.PRODUCTS_STAT_UNIQUE_SUB)

        self._table.set_rows([(p.name, p.total_label) for p in data.products])
        self._table.footer_row = (strings.PRODUCTS_TOTAL_LABEL, stats.total_items_label)

        self._set_chart(data)
        self._fill_groups(self._days_layout, [_make_day_group(day, self._palette) for day in data.days])
        self._fill_groups(
            self._orders_layout,
            [
                group
                for day in data.days
                for group in (
                    _make_day_band(day, self._palette),
                    *(_make_order_group(order, self._palette) for order in day.orders),
                )
            ],
        )
        self._reset_tab()

        self._show_result(True)
        self._update_buttons_state(True)
        self.activate_button_state()

    def activate_button_state(self) -> None:
        self._but_query.update_state(DSButtonState.DEFAULT)
        self._but_clear.update_state(DSButtonState.DEFAULT)

    def prepare_to_fetch(self) -> None:
        self._but_query.update_state(DSButtonState.LOADING)
        self._but_clear.update_state(DSButtonState.DISABLED)

    def clear_content(self) -> None:
        week_start, week_end = _current_week()
        self._date_start.set_date(week_start)
        self._date_end.set_date(week_end)
        self._chart_panel.hide()
        self._fill_groups(self._days_layout, [])
        self._fill_groups(self._orders_layout, [])
        self._reset_tab()
        self._show_result(False)
        self._update_buttons_state(False)


def _current_week() -> tuple[date, date]:
    monday = date.today() - timedelta(days=date.today().weekday())
    return monday, monday + timedelta(days=6)


def _make_groups_layout() -> QVBoxLayout:
    layout = QVBoxLayout()
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(LAYOUT.space16)
    return layout


def _make_groups_page(layout: QVBoxLayout) -> QWidget:
    page = QWidget()
    page.setLayout(layout)
    return page


def _make_group_table(
    products: list[ProductRowModel], show_header: bool, identifier: str
) -> DSTable:
    table = DSTable([
        DSTableColumn(
            strings.PRODUCTS_COLUMN_QUANTITY,
            kind=DSCellKind.NUMBER,
            align=Qt.AlignmentFlag.AlignRight,
            width=_QUANTITY_WIDTH,
        ),
        DSTableColumn(strings.PRODUCTS_COLUMN_PRODUCT, stretch=True),
    ], identifier=identifier)
    table.show_header = show_header
    table.set_rows([(p.quantity_label, p.name) for p in products])
    return table


def _make_group_header(
    palette: DSPalette, *widgets: QWidget, trailing: QWidget | None = None
) -> QWidget:
    header = QWidget()
    header.setObjectName(_GROUP_HEADER_NAME)
    header.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
    header.setStyleSheet(
        f"#{_GROUP_HEADER_NAME} {{ background: {qss_color(palette.surface_subtle)}; }}"
    )
    layout = QHBoxLayout(header)
    layout.setContentsMargins(LAYOUT.space16, LAYOUT.space8, LAYOUT.space16, LAYOUT.space8)
    layout.setSpacing(LAYOUT.space12)
    for widget in widgets:
        layout.addWidget(widget)
    layout.addStretch(1)
    if trailing:
        layout.addWidget(trailing)
    return header


def _make_day_group(day: DayModel, palette: DSPalette) -> DSTable:
    group = ds_part_name(ProductsId.DAY, day.date)
    table = _make_group_table(day.products, show_header=True, identifier=group)
    table.custom_header = _make_group_header(
        palette,
        DSLabel(
            day.date, DSLabelStyle.mono_bold,
            identifier=ds_part_name(group, DSIdentifierPart.TITLE),
        ),
        DSLabel(
            day.summary_label, DSLabelStyle.body_muted,
            identifier=ds_part_name(group, DSIdentifierPart.SUBTITLE),
        ),
    )
    return table


def _make_day_band(day: DayModel, palette: DSPalette) -> QWidget:
    band = _make_group_header(
        palette,
        DSLabel(day.date, DSLabelStyle.mono_bold),
        DSLabel(day.orders_label, DSLabelStyle.body_muted),
    )
    band.setStyleSheet(
        f"#{_GROUP_HEADER_NAME} {{ background: {qss_color(palette.surface_subtle)};"
        f" border: 1px solid {qss_color(palette.border_subtle)}; border-radius: {LAYOUT.radius8}px; }}"
    )
    return band


def _make_order_group(order: OrderModel, palette: DSPalette) -> DSTable:
    group = ds_part_name(ProductsId.ORDER, order.number)
    table = _make_group_table(order.products, show_header=False, identifier=group)
    table.custom_header = _make_group_header(
        palette,
        DSLabel(
            order.number_label, DSLabelStyle.mono_bold,
            identifier=ds_part_name(group, DSIdentifierPart.TITLE),
        ),
        DSBadge(
            order.delivery_type, dot=False,
            identifier=ds_part_name(group, DSIdentifierPart.SUBTITLE),
        ),
        trailing=DSLabel(
            order.phone, DSLabelStyle.mono_muted,
            identifier=ds_part_name(group, DSIdentifierPart.TRAILING),
        ),
    )
    return table
