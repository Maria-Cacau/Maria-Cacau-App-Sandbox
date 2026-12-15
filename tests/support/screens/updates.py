"""Atualização do app: o rodapé, os pop-ups de espera e de instalação e a seção de Configurações."""

import re
from collections.abc import Callable, Iterator
from datetime import datetime

import pytest
from mc_designsystem.components import (DSButton, DSDetailList, DSDialog,
                                        DSLabel, DSNotice, DSProgressBar)
from PyQt6.QtCore import QCoreApplication, QEvent, Qt
from PyQt6.QtWidgets import QApplication, QWidget
from pytestqt.qtbot import QtBot

from maria_cacau.assets import strings
from maria_cacau.core.app_info import AppInfo
from maria_cacau.core.bus import bus
from maria_cacau.core.environment import DATA_DIR
from maria_cacau.core.ids import UpdatesId
from maria_cacau.features.home.sub_features.sidebar.domain.models import \
    SidebarItem
from maria_cacau.features.updates.data import UpdatesRepository
from maria_cacau.features.updates.domain.models import (UpdateState,
                                                        UpdateStatusModel)
from maria_cacau.features.updates.domain.signals import signals
from maria_cacau.features.updates.domain.use_cases import \
    _updates as use_case_module
from maria_cacau.features.updates.presentation import \
    controller as controller_module
from maria_cacau.features.updates.presentation import \
    viewmodel as viewmodel_module
from maria_cacau.features.updates.presentation.section_view import \
    UpdatesSectionView
from maria_cacau.features.updates.presentation.viewmodel import \
    UpdatesViewModel
from maria_cacau.features.updates.presentation.viewmodel import \
    updates as viewmodel
from tests.support.updates import PRODUCTION

from ._screen import Screen
from .settings import SettingsScreen

_TIMEOUT_MS = 5_000
_WORKER_TIMEOUT_S = 10
_ABSENCE_MS = 400  # duas voltas do relógio de espera do viewmodel (200 ms): só para provar que nada acontece
_PERCENT = re.compile(r"\d+%")
_FOOTER_CONTROLS = (
    UpdatesId.FOOTER_DOWNLOAD,
    UpdatesId.FOOTER_INSTALL,
    UpdatesId.FOOTER_PROGRESS,
    UpdatesId.FOOTER_RETRY,
)
_BUILD_MODULES = (use_case_module, viewmodel_module, controller_module)


class UpdatesScreen(Screen):
    sidebar_item = SidebarItem.SETTINGS

    def __init__(self, qtbot: QtBot, window: QWidget) -> None:
        super().__init__(qtbot, window)
        self._settings = SettingsScreen(qtbot, window)
        self._patch = pytest.MonkeyPatch()

    ## Ambiente

    def use_build(self, build: AppInfo) -> None:
        """Troca o executável em execução. A seção de Configurações lê o canal só ao ser criada; a
        instância que já existe é posta no canal novo e relê os detalhes pelo caminho normal."""
        for module in _BUILD_MODULES:
            self._patch.setattr(module, "APP_INFO", build)
        self._sync_section()

    def save_last_check(self, moment: datetime) -> None:
        UpdatesRepository().save_last_check(moment)

    def forget_last_check(self) -> None:
        DATA_DIR.joinpath("update-check.json").unlink(missing_ok=True)

    @property
    def stored_last_check(self) -> datetime | None:
        return UpdatesRepository().last_check()

    @property
    def download_dir_exists(self) -> bool:
        return (DATA_DIR / "updates").exists()

    @property
    def downloaded_files(self) -> list[str]:
        """Arquivos que o download deixou no disco; vazio quando nada utilizável ficou."""
        folder = DATA_DIR / "updates"
        return sorted(path.name for path in folder.glob("*")) if folder.exists() else []

    def close_app(self) -> None:
        """Fecha o app pelo aviso que o Qt dá no encerramento real, sem terminar o processo."""
        QApplication.instance().aboutToQuit.emit()

    def reopen_app(self) -> None:
        """Abre o app como um processo novo sobre o que ficou no disco: o estado do viewmodel volta ao
        início e a verificação de abertura parte do mesmo aviso que o app dá ao terminar de iniciar."""
        self.reset_state()
        bus.app_init_finished.emit()
        self.settle()

    def reset_state(self) -> None:
        self.wait_worker()
        fresh = UpdatesViewModel()
        fresh.executor.shutdown(wait=False)
        vars(viewmodel).update({k: v for k, v in vars(fresh).items() if k != "executor"})
        signals.status_changed.emit(viewmodel.status)
        self.discard_replaced_widgets()

    def wait_worker(self) -> None:
        """Espera o que o viewmodel tem em andamento na thread de trabalho e entrega os signals dele."""
        viewmodel.executor.submit(lambda: None).result(timeout=_WORKER_TIMEOUT_S)
        QCoreApplication.processEvents()

    settle = wait_worker

    def discard_replaced_widgets(self) -> None:
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def restore(self) -> None:
        """Devolve o app ao que era antes do teste: sem tarefa pendente, estado zerado, pasta de
        atualização e data da última verificação apagadas, canal original."""
        if viewmodel.status.state is UpdateState.WAITING:
            viewmodel.cancel_wait()
        viewmodel.cancel()
        self.wait_worker()
        self._patch.undo()
        self.reset_state()
        self._sync_section()
        UpdatesRepository().clear()
        DATA_DIR.joinpath("update-check.json").unlink(missing_ok=True)

    def wait_until(self, condition: Callable[[], bool]) -> None:
        self._qtbot.waitUntil(lambda: bool(condition()), timeout=_TIMEOUT_MS)

    def wait_for_notice(self, text: str, action: str | None = None) -> None:
        """Espera a faixa com o texto e o botão dados: o Qt mostra o botão um instante depois do texto."""
        self.wait_until(lambda: self.notice == text and self.notice_action == action)

    def wait_for_absence(self) -> None:
        """Dá ao app o tempo de ele errar: só prova que algo NÃO acontece."""
        self._qtbot.wait(_ABSENCE_MS)

    ## Navegação

    def open(self) -> None:
        self._settings.open()

    ## Rodapé: ações

    def click_footer_download(self) -> None:
        self.click(UpdatesId.FOOTER_DOWNLOAD)

    def double_click_footer_download(self) -> None:
        self.double_click(UpdatesId.FOOTER_DOWNLOAD)

    def click_footer_install(self) -> None:
        self.click(UpdatesId.FOOTER_INSTALL)

    def double_click_footer_install(self) -> None:
        self.double_click(UpdatesId.FOOTER_INSTALL)

    def click_footer_cancel(self) -> None:
        self.click(UpdatesId.FOOTER_CANCEL)

    def click_footer_retry(self) -> None:
        self.click(UpdatesId.FOOTER_RETRY)

    ## Rodapé: leitura

    @property
    def footer_visible(self) -> bool:
        """Verdadeiro se algum controle do rodapé de atualização aparece para o usuário."""
        return any(self.find(QWidget, control).isVisible() for control in _FOOTER_CONTROLS)

    @property
    def footer_offers_download(self) -> bool:
        return self.find(QWidget, UpdatesId.FOOTER_DOWNLOAD).isVisible()

    @property
    def footer_download_text(self) -> str:
        return self.find(DSButton, UpdatesId.FOOTER_DOWNLOAD).text()

    @property
    def footer_offers_install(self) -> bool:
        return self.find(QWidget, UpdatesId.FOOTER_INSTALL).isVisible()

    @property
    def footer_install_text(self) -> str:
        return self.find(DSButton, UpdatesId.FOOTER_INSTALL).text()

    @property
    def footer_downloading(self) -> bool:
        return self.find(QWidget, UpdatesId.FOOTER_PROGRESS).isVisible()

    @property
    def footer_progress_text(self) -> str:
        """Texto com versão e tamanho baixado ("Baixando 1.5.0 · 10,0 de 40,1 MB")."""
        return self._footer_labels()[0].text()

    @property
    def footer_percent(self) -> int:
        return int(self._footer_labels()[1].text().removesuffix("%"))

    @property
    def footer_bar(self) -> int:
        return round(self.find(DSProgressBar, UpdatesId.FOOTER_PROGRESS).value)

    @property
    def footer_shows_error(self) -> bool:
        return self.find(QWidget, UpdatesId.FOOTER_RETRY).isVisible()

    @property
    def footer_error_text(self) -> str:
        """Mensagem do erro, o texto ao lado de Tentar de novo."""
        retry = self.find(QWidget, UpdatesId.FOOTER_RETRY)
        labels = [label for label in retry.parent().findChildren(DSLabel) if label.isVisible()]
        assert len(labels) == 1, f"Esperada 1 mensagem de erro no rodapé, encontradas {len(labels)}"
        return labels[0].text()

    ## Configurações: ações

    def check(self) -> None:
        self.click(UpdatesId.CHECK)

    def click_notice_action(self) -> None:
        self.wait_until(lambda: self.notice_action is not None)
        self.click(UpdatesId.NOTICE_ACTION)

    ## Configurações: leitura

    @property
    def can_check(self) -> bool:
        return self.is_enabled(UpdatesId.CHECK)

    @property
    def is_checking(self) -> bool:
        return self.find(DSButton, UpdatesId.CHECK).is_loading

    @property
    def notice(self) -> str | None:
        """Texto da faixa; `None` quando ela não aparece."""
        notice = self.find(DSNotice, UpdatesId.NOTICE)
        return notice.text if notice.isVisible() else None

    @property
    def notice_action(self) -> str | None:
        """Texto do botão da faixa (Baixar agora, Atualizar agora, Tentar de novo); `None` sem botão."""
        buttons = self._window.findChildren(DSButton, str(UpdatesId.NOTICE_ACTION))
        visible = [button for button in buttons if button.isVisible()]
        assert len(visible) <= 1, f"Mais de um botão na faixa: {[b.text() for b in visible]}"
        return visible[0].text() if visible else None

    @property
    def notice_percent(self) -> int:
        """Porcentagem que a faixa mostra durante o download."""
        trailing = self.find(DSNotice, UpdatesId.NOTICE).trailing
        assert isinstance(trailing, DSLabel), "A faixa não mostra a porcentagem"
        return int(trailing.text().removesuffix("%"))

    @property
    def details(self) -> dict[str, str]:
        """Linhas de detalhe da seção: rótulo -> valor."""
        return {row.label: row.value for row in self.find(DSDetailList, UpdatesId.DETAILS).rows}

    @property
    def last_check(self) -> str:
        return self.details[strings.UPDATES_ROW_LAST_CHECK]

    @property
    def dev_note_visible(self) -> bool:
        """Motivo de Verificar atualizações estar desativado, mostrado na seção."""
        section = self.find(QWidget, UpdatesId.SECTION)
        notes = [
            label for label in section.findChildren(DSLabel)
            if label.text() == strings.UPDATES_DEV_NOTE
        ]
        assert len(notes) == 1, f"Esperado 1 motivo, encontrados {len(notes)}"
        return notes[0].isVisible()

    ## Pop-ups de andamento

    @property
    def waiting_dialog_open(self) -> bool:
        return self._dialog_open(UpdatesId.DIALOG_WAITING)

    @property
    def installing_dialog_open(self) -> bool:
        return self._dialog_open(UpdatesId.DIALOG_INSTALLING)

    @property
    def waiting_dialog_title(self) -> str:
        return self._open_dialog(UpdatesId.DIALOG_WAITING).title

    @property
    def installing_dialog_title(self) -> str:
        return self._open_dialog(UpdatesId.DIALOG_INSTALLING).title

    def cancel_waiting(self) -> None:
        dialog = self._open_dialog(UpdatesId.DIALOG_WAITING)
        buttons = [b for b in dialog.findChildren(DSButton) if b.text() == strings.BTN_CANCELAR]
        assert len(buttons) == 1, f"Esperado 1 botão Cancelar, encontrados {len(buttons)}"
        self._qtbot.mouseClick(buttons[0], Qt.MouseButton.LeftButton)

    ## Interno

    def _footer_labels(self) -> list[DSLabel]:
        """Os dois rótulos do bloco de download: o texto de progresso e a porcentagem."""
        block = self.find(QWidget, UpdatesId.FOOTER_PROGRESS).parent()
        labels = block.findChildren(DSLabel)
        assert len(labels) == 2, f"Esperados 2 rótulos no download, encontrados {len(labels)}"
        text, percent = labels
        assert _PERCENT.fullmatch(percent.text()) or not percent.text(), "Rótulos do download fora de ordem"
        return [text, percent]

    def _dialog_open(self, identifier: UpdatesId) -> bool:
        return any(d.isVisible() for d in self._window.findChildren(DSDialog, str(identifier)))

    def _open_dialog(self, identifier: UpdatesId) -> DSDialog:
        dialogs = [d for d in self._window.findChildren(DSDialog, str(identifier)) if d.isVisible()]
        assert len(dialogs) == 1, f"Esperado 1 pop-up {str(identifier)!r} aberto, encontrados {len(dialogs)}"
        return dialogs[0]

    def _sync_section(self) -> None:
        views = self._window.findChildren(UpdatesSectionView)
        if not views:
            return
        views[0]._enabled = viewmodel.enabled
        status = viewmodel.status
        signals.status_changed.emit(UpdateStatusModel(UpdateState.CHECKING))
        signals.status_changed.emit(status)


@pytest.fixture
def updates(qtbot: QtBot, main_window, release_source, installer) -> Iterator[UpdatesScreen]:
    screen = UpdatesScreen(qtbot, main_window)
    screen.reset_state()
    UpdatesRepository().clear()
    DATA_DIR.joinpath("update-check.json").unlink(missing_ok=True)
    screen.use_build(PRODUCTION)
    yield screen
    release_source.release_everything()
    screen.restore()
