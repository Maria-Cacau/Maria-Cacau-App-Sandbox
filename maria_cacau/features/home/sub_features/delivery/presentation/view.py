# As telas de Entregas e de Produtos têm a mesma estrutura; extrair a parte comum fica para depois da v6.
# pylint: disable=duplicate-code
"""View da feature Delivery: resumo das entregas do dia e pagamentos pendentes."""

from datetime import date

from mc_designsystem.components import (DSBarChart, DSBarChartItem,
                                        DSBarChartStyle, DSButton,
                                        DSButtonState, DSButtonType,
                                        DSButtonWidth, DSCellKind, DSContainer,
                                        DSDateInput, DSEmptyState, DSImage,
                                        DSInputGroup, DSLabel, DSPalette,
                                        DSScrollArea, DSSectionHeader,
                                        DSStatCard, DSTable, DSTableBadge,
                                        DSTableColumn)
from mc_designsystem.tokens import LAYOUT, DSIcon, DSLabelStyle, DSStatusType
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from maria_cacau.assets import strings
from maria_cacau.core.ids import DeliveriesId

from ..domain.models import DeliverySummaryModel

_DATE_FORMAT = "%d/%m/%y"


class DeliveryView(QWidget):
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
        self._date = DSDateInput(
            strings.DELIVERIES_DATE, date.today(), identifier=DeliveriesId.DATE
        )

        self._but_query = DSButton(
            strings.DELIVERIES_QUERY,
            DSButtonType.PRIMARY,
            image=DSImage.from_icon(DSIcon.SEARCH),
            identifier=DeliveriesId.QUERY,
        )

        self._but_clear = DSButton(
            strings.DELIVERIES_CLEAR, DSButtonType.SECONDARY, identifier=DeliveriesId.CLEAR
        )

        self._filters = DSInputGroup(
            inputs=[self._date],
            actions=[self._but_query, self._but_clear],
        )
        self._filters.set_submit_action(self._but_query)

        # Estado vazio
        self._empty_state = DSEmptyState(
            strings.DELIVERIES_EMPTY_TITLE,
            strings.DELIVERIES_EMPTY_MESSAGE,
            image=DSImage.from_icon(DSIcon.SEARCH),
            identifier=DeliveriesId.EMPTY_STATE,
        )

        # Cards de estatística
        self._stat_total = DSStatCard(
            strings.DELIVERIES_STAT_TOTAL,
            "0",
            strings.DELIVERIES_STAT_TOTAL_SUB,
            identifier=DeliveriesId.STAT_TOTAL,
        )
        self._stat_pendent = DSStatCard(
            strings.DELIVERIES_STAT_PENDENT,
            "0",
            strings.DELIVERIES_STAT_PENDENT_SUB,
            accent=DSStatusType.WARNING.color,
            identifier=DeliveriesId.STAT_PENDENT,
        )
        self._stat_carriers = DSStatCard(
            strings.DELIVERIES_STAT_CARRIERS,
            "0",
            strings.DELIVERIES_STAT_CARRIERS_SUB,
            accent=DSStatusType.INFO.color,
            identifier=DeliveriesId.STAT_CARRIERS,
        )

        # Gráfico por transportadora
        self._section_carriers = DSSectionHeader(strings.DELIVERIES_SECTION_CARRIERS)
        self._chart_panel = DSContainer(shadow=False)
        self._chart_layout = QVBoxLayout(self._chart_panel)
        self._chart_layout.setContentsMargins(*[self._chart_panel.padding] * 4)
        self._chart = DSBarChart(
            style=DSBarChartStyle.ROUNDED, highlight_max=True, identifier=DeliveriesId.CHART
        )
        self._chart_layout.addWidget(self._chart)

        # Seção de pagamentos pendentes
        self._but_save = DSButton(
            strings.BTN_SALVAR,
            DSButtonType.SECONDARY,
            DSButtonWidth.AUTO,
            image=DSImage.from_icon(DSIcon.SAVE),
            identifier=DeliveriesId.SAVE,
        )

        self._but_copy = DSButton(
            strings.BTN_COPIAR,
            DSButtonType.SECONDARY,
            DSButtonWidth.AUTO,
            image=DSImage.from_icon(DSIcon.COPY),
            identifier=DeliveriesId.COPY,
        )

        self._section = DSSectionHeader(strings.DELIVERIES_SECTION_PENDENT)
        self._section.add_action(self._but_copy)
        self._section.add_action(self._but_save)

        # Tabela
        self._table = DSTable([
            DSTableColumn(strings.DELIVERIES_COLUMN_NUMBER, kind=DSCellKind.MONO, width=140),
            DSTableColumn(strings.DELIVERIES_COLUMN_NAME, stretch=True),
            DSTableColumn(strings.DELIVERIES_COLUMN_CARRIER, kind=DSCellKind.BADGE, width=180),
            DSTableColumn(strings.DELIVERIES_COLUMN_PHONE, kind=DSCellKind.MONO, width=160),
            DSTableColumn(
                strings.DELIVERIES_COLUMN_AMOUNT,
                kind=DSCellKind.NUMBER,
                align=Qt.AlignmentFlag.AlignRight,
                width=160,
            ),
        ], identifier=DeliveriesId.TABLE)

        self._no_pendent = DSLabel(
            strings.DELIVERIES_NO_PENDENT,
            DSLabelStyle.body_muted,
            identifier=DeliveriesId.NO_PENDENT,
        )

    def _setup_layout(self) -> None:
        self._result = QWidget()
        stats = QHBoxLayout()
        stats.setSpacing(LAYOUT.space16)
        for card in (self._stat_total, self._stat_pendent, self._stat_carriers):
            stats.addWidget(card)

        result_layout = QVBoxLayout(self._result)
        result_layout.setContentsMargins(0, 0, 0, 0)
        result_layout.setSpacing(LAYOUT.space16)
        result_layout.addLayout(stats)
        result_layout.addWidget(self._section_carriers)
        result_layout.addWidget(self._chart_panel)
        result_layout.addWidget(self._section)
        result_layout.addWidget(self._table)
        result_layout.addWidget(self._no_pendent)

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

    def _make_header(self) -> QVBoxLayout:
        header = QVBoxLayout()
        header.setSpacing(LAYOUT.space4)
        header.addWidget(DSLabel(strings.DELIVERIES_TITLE, DSLabelStyle.title))
        header.addWidget(DSLabel(strings.DELIVERIES_SUBTITLE, DSLabelStyle.body_muted))
        return header

    ## MARK: - Private

    def _update_buttons_state(self, enabled: bool) -> None:
        state = DSButtonState.DEFAULT if enabled else DSButtonState.DISABLED
        self._but_copy.update_state(state)
        self._but_save.update_state(state)

    def _show_result(self, visible: bool) -> None:
        self._result.setVisible(visible)
        self._empty_state.setVisible(not visible)

    def _set_chart(self, data: DeliverySummaryModel) -> None:
        self._chart.maximum = data.stats.total
        self._chart.set_items(
            [DSBarChartItem(r.label, r.value, r.text) for r in data.carrier_rows]
        )
        has_carriers = bool(data.carrier_rows)
        self._section_carriers.setVisible(has_carriers)
        self._chart_panel.setVisible(has_carriers)

    ## MARK: - Public

    def get_date(self) -> str:
        return self._date.date.strftime(_DATE_FORMAT)

    def update_data(self, data: DeliverySummaryModel) -> None:
        stats = data.stats
        self._stat_total.set_value(
            str(stats.total),
            strings.DELIVERIES_STAT_TOTAL_SUB.format(date=data.date_label),
        )
        self._stat_pendent.set_value(str(stats.pendent), strings.DELIVERIES_STAT_PENDENT_SUB)
        self._stat_carriers.set_value(str(stats.carriers), strings.DELIVERIES_STAT_CARRIERS_SUB)

        self._set_chart(data)
        self._table.set_rows([
            (
                row.number,
                row.name,
                DSTableBadge(row.carrier),
                row.phone,
                row.amount,
            )
            for row in data.pendent_rows
        ])
        has_pendent = bool(data.pendent_rows)
        self._table.setVisible(has_pendent)
        self._no_pendent.setVisible(not has_pendent)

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
        self._date.set_date(date.today())
        self._show_result(False)
        self._update_buttons_state(False)

