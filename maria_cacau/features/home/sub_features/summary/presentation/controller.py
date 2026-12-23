"""Controller da feature Summary: conecta signals da view ao ViewModel e trata respostas."""

import time

from maria_cacau.assets import strings
from maria_cacau.core.observability import observability
from maria_cacau.shared.report import ReportControllerMixin

from ..domain.events import FeatureEvents as ObsEv
from ..domain.models import ProductsSummaryModel
from ..domain.signals import signals
from .view import SummaryView
from .viewmodel import SummaryViewModel


class SummaryController(ReportControllerMixin):
    _copy_event = ObsEv.COPY_REPORT_ACTION
    _save_event = ObsEv.SAVE_REPORT_ACTION
    _error_event = ObsEv.ERROR

    def __init__(self) -> None:
        self.view = SummaryView()
        self.viewmodel = SummaryViewModel()
        self._summary: ProductsSummaryModel | None = None
        self._start_time: float | None = None
        self._setup_actions()

    def _setup_actions(self) -> None:
        self.view.generate_report.connect(self.on_generate_report)
        self.view.clear_report.connect(self.on_clear_report)
        self.view.copy_report.connect(self.on_copy_report)
        self.view.save_report.connect(self.on_save_report)

        signals.report_generated.connect(self.handle_report_generated)
        signals.error.connect(self.handle_error)

    ## Ações de botões

    def on_generate_report(self) -> None:
        start, end = self.view.get_date_range()
        self.viewmodel.on_generate(start, end)
        self.view.prepare_to_fetch()
        self._start_time = time.time()
        observability.log(ObsEv.GENERATE_REPORT_ACTION)

    ## Respostas

    def handle_report_generated(self, data: ProductsSummaryModel) -> None:
        self._summary = data
        self.view.update_data(data)
        duration_s = round(time.time() - self._start_time, 1) if self._start_time else None
        observability.log(ObsEv.QUERY, start=data.start, end=data.end, duration_s=duration_s)
        self._start_time = None

    ## Privado

    @staticmethod
    def _default_file_name(summary: ProductsSummaryModel) -> str:
        return strings.PRODUCTS_SAVE_FILENAME.format(
            start=summary.start.replace("/", "-"),
            end=summary.end.replace("/", "-"),
        )
