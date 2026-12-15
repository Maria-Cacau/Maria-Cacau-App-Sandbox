"""`UpdatesViewModel`: a máquina de estados da atualização.

Cenários:
- canal dev ou código-fonte nunca verifica; só o executável da main verifica;
- verificação: CHECKING enquanto roda, AVAILABLE/READY/UP_TO_DATE conforme o use case; nada novo
  durante outra verificação ou download; só a verificação de abertura avisa a tela;
- falha ao verificar volta ao estado anterior, ou a READY se há arquivo baixado mais novo e nada
  tinha sido visto antes; erro ao ler o arquivo pendente não muda o estado;
- falhas: sobem a cada download ou instalação recusados, aparecem no rodapé só na 1ª, seguem
  contadas ao verificar de novo a mesma versão (inclusive em AVAILABLE) e zeram com versão
  diferente ou com um download bem-sucedido;
- download: só de AVAILABLE ou de falha; clique duplo baixa uma vez; cancelar volta a AVAILABLE
  sem contar falha e sem sobrar progresso; hash/tamanho recusado vira VERIFY_FAILED; outro erro vira
  DOWNLOAD_FAILED; progresso de 0 a 100 e limitado no tempo;
- instalação: só de READY ou de falha de instalação; arquivo recusado apaga o arquivo e vira
  VERIFY_FAILED; outro erro vira INSTALL_FAILED; sucesso avisa a tela a fechar o app;
- espera: com trabalho em andamento fica WAITING sem instalar e tenta de novo a cada 200 ms; instala
  sozinho quando tudo termina, uma vez só; desistir volta ao estado anterior e nada é instalado depois;
  desistir sem esperar não tem efeito; durante a espera não verifica nem baixa;
- abertura com marca de instalação: app na versão de antes avisa a tela com o erro e registra a falha; em outra versão só registra o sucesso; a marca some nos dois casos;
- o estado lido dentro do slot do signal já é o emitido; a data da última verificação vem do use case.

Fora deste arquivo: a decisão da versão e o disco (use case e repository) e os eventos de log.
Os signals e o registro de tarefas em segundo plano são próprios de cada teste: os globais seguem intactos.
"""

import time
from collections.abc import Iterator
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from maria_cacau.core.app_info import AppChannel
from maria_cacau.core.background_tasks import BackgroundTasks
from maria_cacau.core.environment import DATA_DIR
from maria_cacau.core.error import ErrorModel
from maria_cacau.features.updates.constants import INSTALL_PENDING_NAME
from maria_cacau.features.updates.domain.errors import (
    UpdateCancelledError, UpdateError, UpdateVerificationError)
from maria_cacau.features.updates.domain.events import FeatureEvents
from maria_cacau.features.updates.domain.models import (ReleaseModel,
                                                        UpdateOfferModel,
                                                        UpdateState,
                                                        UpdateStatusModel)
from maria_cacau.features.updates.domain.signals import UpdatesSignals
from maria_cacau.features.updates.domain.use_cases import \
    _pending_install as pending_module
from maria_cacau.features.updates.presentation import \
    viewmodel as viewmodel_module
from maria_cacau.features.updates.presentation.viewmodel import \
    UpdatesViewModel
from tests.mocks.observability import spy_log
from tests.mocks.updates import (BusyTasks, DeferredExecutor,
                                 InstallUseCaseSpy, TimerSpy, UseCaseSpy,
                                 fake_app_info)

_V10 = ReleaseModel('6.10.0', 'https://x/a', 'a' * 64, 200)
_V11 = ReleaseModel('6.11.0', 'https://x/b', 'b' * 64, 400)


class _Harness:
    def __init__(self) -> None:
        self.vm = UpdatesViewModel()
        self.signals = UpdatesSignals()
        self.timer = TimerSpy()
        self.busy = BusyTasks()
        self.others: list[BusyTasks] = []
        self.executor = DeferredExecutor()
        self.use_case = UseCaseSpy()
        self.vm.executor = self.executor
        self.vm.use_case = self.use_case
        self.install_use_case = InstallUseCaseSpy()
        self.vm.install_use_case = self.install_use_case
        self.statuses: list[UpdateStatusModel] = []
        self.launch: list[UpdateOfferModel] = []
        self.installs = 0
        self.seen_in_slot: list[tuple[UpdateStatusModel, UpdateStatusModel]] = []

    def run(self) -> None:
        self.executor.run_all()

    def seed(self, state: UpdateState, release: ReleaseModel | None = _V10, failures: int = 0) -> None:
        self.vm._status = UpdateStatusModel(state, release, failures=failures)


@pytest.fixture
def h(monkeypatch: pytest.MonkeyPatch) -> Iterator[_Harness]:
    monkeypatch.setattr(viewmodel_module, 'APP_INFO', fake_app_info('6.9.0', AppChannel.STABLE))
    monkeypatch.setattr(BackgroundTasks, '_instances', type(BackgroundTasks._instances)())
    harness = _Harness()
    monkeypatch.setattr(viewmodel_module, 'signals', harness.signals)
    monkeypatch.setattr(viewmodel_module, 'QTimer', harness.timer)

    def on_status(status: UpdateStatusModel) -> None:
        harness.statuses.append(status)
        harness.seen_in_slot.append((status, harness.vm.status))

    def on_install() -> None:
        harness.installs += 1

    harness.signals.status_changed.connect(on_status)
    harness.signals.found_on_launch.connect(harness.launch.append)
    harness.signals.install_started.connect(on_install)
    yield harness
    harness.busy.close()
    for other in harness.others:
        other.close()


def _found(release: ReleaseModel, state: UpdateState = UpdateState.AVAILABLE) -> UpdateStatusModel:
    return UpdateStatusModel(state, release=release)


class TestUpdatesViewModelEnabled:
    @pytest.mark.parametrize(('channel', 'enabled'), [(AppChannel.STABLE, True), (AppChannel.DEV, False)])
    def test_only_the_stable_channel_is_enabled(
        self, h: _Harness, monkeypatch: pytest.MonkeyPatch, channel: AppChannel, enabled: bool
    ) -> None:
        """Só o executável da main verifica atualização."""
        # Given
        monkeypatch.setattr(viewmodel_module, 'APP_INFO', fake_app_info(channel=channel))

        # When
        result = h.vm.enabled

        # Then
        assert result is enabled

    @pytest.mark.parametrize('entry', ['start', 'check'])
    def test_dev_build_never_checks(self, h: _Harness, monkeypatch: pytest.MonkeyPatch, entry: str) -> None:
        """No canal dev nada é enfileirado, nenhum estado muda e a rede não é tocada."""
        # Given
        monkeypatch.setattr(viewmodel_module, 'APP_INFO', fake_app_info(channel=AppChannel.DEV))
        h.use_case.check_results.append(_found(_V10))

        # When
        getattr(h.vm, entry)()
        h.run()

        # Then
        assert h.vm.status.state is UpdateState.IDLE
        assert h.use_case.check_results == [_found(_V10)]
        assert h.statuses == []


class TestUpdatesViewModelCheck:
    def test_checking_state_shows_while_it_runs(self, h: _Harness) -> None:
        """Entre pedir e terminar, o estado é CHECKING."""
        # Given
        h.use_case.check_results.append(_found(_V10))

        # When
        h.vm.check()

        # Then
        assert h.vm.status.state is UpdateState.CHECKING
        h.run()
        assert h.vm.status == _found(_V10)

    @pytest.mark.parametrize('state', [UpdateState.CHECKING, UpdateState.DOWNLOADING, UpdateState.INSTALLING])
    def test_busy_states_ignore_a_new_check(self, h: _Harness, state: UpdateState) -> None:
        """Verificar de novo no meio de outra operação não faz nada."""
        # Given
        h.seed(state)
        h.use_case.check_results.append(_found(_V11))

        # When
        h.vm.check()
        h.run()

        # Then
        assert h.vm.status.state is state
        assert h.use_case.check_results == [_found(_V11)]

    def test_launch_check_offers_the_download_of_a_new_version(self, h: _Harness) -> None:
        """Versão nova ainda não baixada: o pop-up pergunta se quer baixar, com a versão atual e a nova."""
        # Given
        h.use_case.check_results.append(_found(_V10, UpdateState.AVAILABLE))

        # When
        h.vm.start()
        h.run()

        # Then
        assert h.launch == [UpdateOfferModel(
            title='Nova atualização disponível',
            message='A versão 6.10.0 está disponível. Você está na 6.9.0.',
            confirm_text='Baixar agora',
            identifier='updates.dialog_available',
        )]

    def test_launch_check_offers_the_install_of_a_downloaded_version(self, h: _Harness) -> None:
        """Versão já baixada: o pop-up pergunta se quer instalar."""
        # Given
        h.use_case.check_results.append(_found(_V11, UpdateState.READY))

        # When
        h.vm.start()
        h.run()

        # Then
        assert h.launch == [UpdateOfferModel(
            title='Versão pronta para instalar',
            message='A versão 6.11.0 já está disponível. Deseja instalar agora? '
                    'O app vai fechar e abrir de novo sozinho.',
            confirm_text='Atualizar agora',
            identifier='updates.dialog_ready',
        )]

    def test_launch_offer_is_made_once_per_check(self, h: _Harness) -> None:
        """Cada verificação de abertura gera um único pop-up."""
        # Given
        h.use_case.check_results.append(_found(_V10, UpdateState.AVAILABLE))

        # When
        h.vm.start()
        h.run()
        h.run()

        # Then
        assert len(h.launch) == 1

    def test_launch_check_stays_quiet_when_up_to_date(self, h: _Harness) -> None:
        """Em dia não avisa nada."""
        # Given
        h.use_case.check_results.append(_found(_V10, UpdateState.UP_TO_DATE))

        # When
        h.vm.start()
        h.run()

        # Then
        assert h.launch == []
        assert h.vm.status.state is UpdateState.UP_TO_DATE

    def test_manual_check_does_not_announce(self, h: _Harness) -> None:
        """A verificação pedida em Configurações atualiza o estado sem abrir o aviso de abertura."""
        # Given
        h.use_case.check_results.append(_found(_V10))

        # When
        h.vm.check()
        h.run()

        # Then
        assert h.launch == []
        assert h.vm.status.state is UpdateState.AVAILABLE

    def test_failure_goes_back_to_the_previous_state(self, h: _Harness) -> None:
        """Se falha com algo já visto, o estado volta ao que era."""
        # Given
        h.seed(UpdateState.UP_TO_DATE, _V10)
        h.use_case.check_results.append(ConnectionError('offline'))

        # When
        h.vm.check()
        h.run()

        # Then
        assert h.vm.status == UpdateStatusModel(UpdateState.UP_TO_DATE, _V10)
        assert h.launch == []

    def test_failure_on_launch_does_not_announce(self, h: _Harness) -> None:
        """Falha na abertura, sem nada pendente, não avisa a tela."""
        # Given
        h.use_case.check_results.append(ConnectionError('offline'))

        # When
        h.vm.start()
        h.run()

        # Then
        assert h.vm.status == UpdateStatusModel()
        assert h.launch == []

    def test_failure_without_history_falls_to_ready_when_a_file_is_waiting(self, h: _Harness) -> None:
        """Sem internet, mas com o arquivo de uma abertura anterior no disco: READY."""
        # Given
        h.use_case.check_results.append(ConnectionError('offline'))
        h.use_case.pending_result = _V10

        # When
        h.vm.start()
        h.run()

        # Then
        assert h.vm.status == UpdateStatusModel(UpdateState.READY, _V10)
        assert [offer.identifier for offer in h.launch] == ['updates.dialog_ready']

    def test_failure_with_history_ignores_the_waiting_file(self, h: _Harness) -> None:
        """Já tinha visto uma release: a falha não troca o estado por outro."""
        # Given
        h.seed(UpdateState.UP_TO_DATE, _V11)
        h.use_case.check_results.append(ConnectionError('offline'))
        h.use_case.pending_result = _V10

        # When
        h.vm.check()
        h.run()

        # Then
        assert h.vm.status == UpdateStatusModel(UpdateState.UP_TO_DATE, _V11)

    def test_failure_without_history_and_without_file_stays_idle(self, h: _Harness) -> None:
        """Nada visto e nada baixado: segue ocioso."""
        # Given
        h.use_case.check_results.append(ConnectionError('offline'))

        # When
        h.vm.check()
        h.run()

        # Then
        assert h.vm.status == UpdateStatusModel()

    def test_failure_reading_the_waiting_file_keeps_idle(self, h: _Harness) -> None:
        """Erro ao ler o arquivo pendente também não derruba a verificação."""
        # Given
        h.use_case.check_results.append(ConnectionError('offline'))
        h.use_case.pending_result = OSError('disco')

        # When
        h.vm.check()
        h.run()

        # Then
        assert h.vm.status == UpdateStatusModel()

    def test_failure_keeps_the_failure_count_of_the_previous_state(self, h: _Harness) -> None:
        """Voltar ao estado anterior preserva as falhas dele."""
        # Given
        h.seed(UpdateState.DOWNLOAD_FAILED, _V10, failures=2)
        h.use_case.check_results.append(ConnectionError('offline'))

        # When
        h.vm.check()
        h.run()

        # Then
        assert h.vm.status == UpdateStatusModel(UpdateState.DOWNLOAD_FAILED, _V10, failures=2)


class TestUpdatesViewModelFailureCount:
    @pytest.mark.parametrize('failures', [2, 5])
    def test_same_version_keeps_the_failures_so_the_footer_stays_quiet(self, h: _Harness, failures: int) -> None:
        """Verificar de novo a mesma versão com falhas anteriores deixa AVAILABLE sem rodapé."""
        # Given
        h.seed(UpdateState.DOWNLOAD_FAILED, _V10, failures=failures)
        h.use_case.check_results.append(_found(_V10))

        # When
        h.vm.check()
        h.run()

        # Then
        assert h.vm.status.state is UpdateState.AVAILABLE
        assert h.vm.status.failures == failures
        assert h.vm.status.footer_visible is False

    def test_one_failure_still_shows_the_footer_after_checking_again(self, h: _Harness) -> None:
        """Com uma falha só, o rodapé ainda aparece em AVAILABLE."""
        # Given
        h.seed(UpdateState.DOWNLOAD_FAILED, _V10, failures=1)
        h.use_case.check_results.append(_found(_V10))

        # When
        h.vm.check()
        h.run()

        # Then
        assert (h.vm.status.failures, h.vm.status.footer_visible) == (1, True)

    def test_different_version_zeroes_the_failures(self, h: _Harness) -> None:
        """Release nova recomeça do zero, com o rodapé de volta."""
        # Given
        h.seed(UpdateState.DOWNLOAD_FAILED, _V10, failures=3)
        h.use_case.check_results.append(_found(_V11))

        # When
        h.vm.check()
        h.run()

        # Then
        assert (h.vm.status.release, h.vm.status.failures, h.vm.status.footer_visible) == (_V11, 0, True)

    def test_first_check_has_no_failures(self, h: _Harness) -> None:
        """Sem release anterior, nada a herdar."""
        # Given
        h.use_case.check_results.append(_found(_V10))

        # When
        h.vm.check()
        h.run()

        # Then
        assert h.vm.status.failures == 0

    def test_successful_download_zeroes_the_failures(self, h: _Harness) -> None:
        """Baixar com sucesso depois de falhar zera a conta."""
        # Given
        h.seed(UpdateState.DOWNLOAD_FAILED, _V10, failures=2)

        # When
        h.vm.download()
        h.run()

        # Then
        assert h.vm.status == UpdateStatusModel(UpdateState.READY, _V10, received=200, failures=0)

    def test_failures_grow_by_one_per_refused_attempt(self, h: _Harness) -> None:
        """Cada download recusado soma uma falha; a 2ª esconde o rodapé."""
        # Given
        h.seed(UpdateState.AVAILABLE, _V10)
        h.use_case.download_error = UpdateVerificationError('hash')

        # When
        h.vm.download()
        h.run()
        first = h.vm.status
        h.vm.download()
        h.run()
        second = h.vm.status

        # Then
        assert (first.failures, first.footer_visible) == (1, True)
        assert (second.failures, second.footer_visible) == (2, False)


class TestUpdatesViewModelDownload:
    @pytest.mark.parametrize('state', [UpdateState.AVAILABLE, UpdateState.DOWNLOAD_FAILED, UpdateState.VERIFY_FAILED])
    def test_downloads_from_available_or_failure(self, h: _Harness, state: UpdateState) -> None:
        """Os três estados que oferecem baixar de fato baixam."""
        # Given
        h.seed(state, _V10)

        # When
        h.vm.download()
        assert h.vm.status.state is UpdateState.DOWNLOADING
        h.run()

        # Then
        assert h.use_case.downloads == [_V10]
        assert h.vm.status.state is UpdateState.READY

    @pytest.mark.parametrize('state', [
        UpdateState.IDLE, UpdateState.CHECKING, UpdateState.UP_TO_DATE, UpdateState.DOWNLOADING,
        UpdateState.READY, UpdateState.INSTALLING, UpdateState.INSTALL_FAILED,
    ])
    def test_other_states_do_not_download(self, h: _Harness, state: UpdateState) -> None:
        """Nos demais estados o pedido é ignorado."""
        # Given
        h.seed(state, _V10)

        # When
        h.vm.download()
        h.run()

        # Then
        assert h.use_case.downloads == []
        assert h.vm.status.state is state

    def test_without_release_does_not_download(self, h: _Harness) -> None:
        """Sem release conhecida não há o que baixar."""
        # Given
        h.seed(UpdateState.AVAILABLE, None)

        # When
        h.vm.download()
        h.run()

        # Then
        assert h.use_case.downloads == []

    def test_double_click_downloads_once(self, h: _Harness) -> None:
        """Dois cliques seguidos antes de o trabalho começar baixam uma vez só."""
        # Given
        h.seed(UpdateState.AVAILABLE, _V10)

        # When
        h.vm.download()
        h.vm.download()
        h.run()

        # Then
        assert h.use_case.downloads == [_V10]

    def test_cancel_goes_back_to_available_without_failure_or_progress(self, h: _Harness) -> None:
        """Cancelar volta a AVAILABLE, sem contar falha e sem progresso guardado."""
        # Given
        h.seed(UpdateState.AVAILABLE, _V10)
        h.use_case.download_progress = [50]
        h.use_case.download_error = UpdateCancelledError('cancelado')

        # When
        h.vm.download()
        h.vm.cancel()
        h.run()

        # Then
        assert h.use_case.cancelled_seen == [True]
        assert h.vm.status == UpdateStatusModel(UpdateState.AVAILABLE, _V10, received=0, failures=0)

    def test_cancel_from_a_previous_download_does_not_stick(self, h: _Harness) -> None:
        """O cancelamento anterior não aborta o download seguinte."""
        # Given
        h.seed(UpdateState.AVAILABLE, _V10)
        h.vm.cancel()

        # When
        h.vm.download()
        h.run()

        # Then
        assert h.use_case.cancelled_seen == [False]
        assert h.vm.status.state is UpdateState.READY

    def test_cancel_keeps_the_failures_of_before(self, h: _Harness) -> None:
        """Cancelar depois de falhas não as zera nem soma."""
        # Given
        h.seed(UpdateState.DOWNLOAD_FAILED, _V10, failures=1)
        h.use_case.download_error = UpdateCancelledError('cancelado')

        # When
        h.vm.download()
        h.run()

        # Then
        assert (h.vm.status.state, h.vm.status.failures) == (UpdateState.AVAILABLE, 1)

    def test_refused_file_is_verify_failed(self, h: _Harness) -> None:
        """Hash ou tamanho errado vira VERIFY_FAILED, com uma falha a mais."""
        # Given
        h.seed(UpdateState.AVAILABLE, _V10)
        h.use_case.download_progress = [80]
        h.use_case.download_error = UpdateVerificationError('hash')

        # When
        h.vm.download()
        h.run()

        # Then
        assert h.vm.status == UpdateStatusModel(UpdateState.VERIFY_FAILED, _V10, received=0, failures=1)

    @pytest.mark.parametrize('error', [UpdateError('x'), ConnectionError('offline'), OSError('disco cheio')])
    def test_other_errors_are_download_failed(self, h: _Harness, error: Exception) -> None:
        """Rede ou disco falhando vira DOWNLOAD_FAILED, com uma falha a mais."""
        # Given
        h.seed(UpdateState.VERIFY_FAILED, _V10, failures=1)
        h.use_case.download_error = error

        # When
        h.vm.download()
        h.run()

        # Then
        assert h.vm.status == UpdateStatusModel(UpdateState.DOWNLOAD_FAILED, _V10, received=0, failures=2)

    def test_success_is_ready_with_the_whole_size_received(self, h: _Harness) -> None:
        """Concluído: READY com 100 %."""
        # Given
        h.seed(UpdateState.AVAILABLE, _V11)

        # When
        h.vm.download()
        h.run()

        # Then
        assert (h.vm.status.state, h.vm.status.received, h.vm.status.percent) == (UpdateState.READY, 400, 100)

    def test_progress_is_zero_to_one_hundred_and_throttled(self, h: _Harness, monkeypatch: pytest.MonkeyPatch) -> None:
        """Avisos de progresso a cada 0,1 s, sempre entre 0 e 100."""
        # Given
        h.seed(UpdateState.AVAILABLE, _V10)
        clock = iter([100.0, 100.05, 100.2, 100.25, 100.4])
        monkeypatch.setattr(viewmodel_module.time, 'monotonic', lambda: next(clock))
        h.use_case.download_progress = [20, 60, 100, 150, 200]

        # When
        h.vm.download()
        h.run()

        # Then
        progress = [s.percent for s in h.statuses if s.state is UpdateState.DOWNLOADING]
        assert progress == [0, 10, 50, 100]
        assert all(0 <= value <= 100 for value in progress)

    def test_download_starts_at_zero_even_after_a_previous_attempt(self, h: _Harness) -> None:
        """Um novo download não herda o progresso do anterior."""
        # Given
        h.vm._status = UpdateStatusModel(UpdateState.DOWNLOAD_FAILED, _V10, received=150)

        # When
        h.vm.download()

        # Then
        assert (h.vm.status.state, h.vm.status.received, h.vm.status.percent) == (UpdateState.DOWNLOADING, 0, 0)


class TestUpdatesViewModelInstall:
    @pytest.mark.parametrize('state', [UpdateState.READY, UpdateState.INSTALL_FAILED])
    def test_installs_from_ready_or_install_failure(self, h: _Harness, state: UpdateState) -> None:
        """Pronto, ou falhou ao instalar: instala e avisa a tela a fechar o app."""
        # Given
        h.seed(state, _V10)

        # When
        h.vm.install()
        assert h.vm.status.state is UpdateState.INSTALLING
        h.run()

        # Then
        assert h.install_use_case.installs == [_V10]
        assert h.installs == 1
        assert h.vm.status.state is UpdateState.INSTALLING

    @pytest.mark.parametrize('state', [
        UpdateState.IDLE, UpdateState.CHECKING, UpdateState.UP_TO_DATE, UpdateState.AVAILABLE,
        UpdateState.DOWNLOADING, UpdateState.INSTALLING, UpdateState.DOWNLOAD_FAILED, UpdateState.VERIFY_FAILED,
    ])
    def test_other_states_do_not_install(self, h: _Harness, state: UpdateState) -> None:
        """Sem arquivo pronto, nada é instalado."""
        # Given
        h.seed(state, _V10)

        # When
        h.vm.install()
        h.run()

        # Then
        assert h.install_use_case.installs == []
        assert h.installs == 0

    def test_without_release_does_not_install(self, h: _Harness) -> None:
        """Sem release não há o que instalar."""
        # Given
        h.seed(UpdateState.READY, None)

        # When
        h.vm.install()
        h.run()

        # Then
        assert h.install_use_case.installs == []

    def test_double_click_installs_once(self, h: _Harness) -> None:
        """Clique duplo em instalar não lança o instalador duas vezes."""
        # Given
        h.seed(UpdateState.READY, _V10)

        # When
        h.vm.install()
        h.vm.install()
        h.run()

        # Then
        assert h.install_use_case.installs == [_V10]

    def test_refused_file_clears_it_and_is_verify_failed(self, h: _Harness) -> None:
        """Arquivo recusado na conferência final é apagado e conta como falha de verificação."""
        # Given
        h.seed(UpdateState.READY, _V10, failures=1)
        h.install_use_case.error = UpdateVerificationError('hash')

        # When
        h.vm.install()
        h.run()

        # Then
        assert h.use_case.clears == 1
        assert h.installs == 0
        assert h.vm.status == UpdateStatusModel(UpdateState.VERIFY_FAILED, _V10, received=0, failures=2)

    @pytest.mark.parametrize('error', [UpdateError('só no Windows'), OSError('em uso')])
    def test_other_errors_are_install_failed_and_keep_the_file(self, h: _Harness, error: Exception) -> None:
        """Falha ao lançar o instalador mantém o arquivo e conta uma falha."""
        # Given
        h.seed(UpdateState.READY, _V10, failures=0)
        h.install_use_case.error = error

        # When
        h.vm.install()
        h.run()

        # Then
        assert h.use_case.clears == 0
        assert h.installs == 0
        assert h.vm.status == UpdateStatusModel(UpdateState.INSTALL_FAILED, _V10, failures=1)

    def test_install_failed_can_be_retried(self, h: _Harness) -> None:
        """Depois de INSTALL_FAILED, tentar de novo instala."""
        # Given
        h.seed(UpdateState.READY, _V10)
        h.install_use_case.error = OSError('em uso')
        h.vm.install()
        h.run()
        h.install_use_case.error = None

        # When
        h.vm.install()
        h.run()

        # Then
        assert h.install_use_case.installs == [_V10, _V10]
        assert h.installs == 1


class TestUpdatesViewModelWaiting:
    def test_waits_without_installing_while_something_runs(self, h: _Harness) -> None:
        """Com trabalho em andamento, instalar fica em espera e nada é instalado."""
        # Given
        h.seed(UpdateState.READY, _V10, failures=1)
        h.busy.ready = False

        # When
        h.vm.install()
        h.run()

        # Then
        assert h.vm.status == UpdateStatusModel(UpdateState.WAITING, _V10, failures=1)
        assert h.install_use_case.installs == []
        assert [interval for interval, _ in h.timer.scheduled] == [200]

    def test_keeps_waiting_while_still_busy(self, h: _Harness) -> None:
        """A cada 200 ms pergunta de novo; ocupado, continua esperando e agenda a próxima."""
        # Given
        h.seed(UpdateState.READY, _V10)
        h.busy.ready = False
        h.vm.install()

        # When
        h.timer.fire()
        h.timer.fire()
        h.run()

        # Then
        assert h.vm.status.state is UpdateState.WAITING
        assert len(h.timer.scheduled) == 1
        assert h.install_use_case.installs == []

    def test_installs_by_itself_when_everything_finishes(self, h: _Harness) -> None:
        """Quando o último trabalho termina, a instalação começa sem novo clique, uma vez."""
        # Given
        h.seed(UpdateState.READY, _V10)
        h.busy.ready = False
        h.vm.install()
        h.busy.ready = True

        # When
        h.timer.fire()
        assert h.vm.status.state is UpdateState.INSTALLING
        h.run()

        # Then
        assert h.install_use_case.installs == [_V10]
        assert h.installs == 1
        assert h.timer.scheduled == []

    def test_one_busy_item_among_ready_ones_keeps_waiting(self, h: _Harness) -> None:
        """Basta um item ocupado para não instalar."""
        # Given
        other = BusyTasks()
        h.others.append(other)
        other.ready = False
        h.seed(UpdateState.READY, _V10)
        h.vm.install()

        # When
        h.run()

        # Then
        assert h.vm.status.state is UpdateState.WAITING
        assert h.install_use_case.installs == []

    def test_waits_from_install_failed_and_returns_there(self, h: _Harness) -> None:
        """Também espera a partir de INSTALL_FAILED; ao desistir volta a ele, com as falhas."""
        # Given
        h.seed(UpdateState.INSTALL_FAILED, _V10, failures=2)
        h.busy.ready = False
        h.vm.install()

        # When
        h.vm.cancel_wait()

        # Then
        assert h.vm.status == UpdateStatusModel(UpdateState.INSTALL_FAILED, _V10, failures=2)

    def test_cancel_wait_returns_to_ready_and_never_installs_later(self, h: _Harness) -> None:
        """Desistir volta a READY; quando o trabalho termina, nada é instalado."""
        # Given
        h.seed(UpdateState.READY, _V10, failures=1)
        h.busy.ready = False
        h.vm.install()

        # When
        h.vm.cancel_wait()
        h.busy.ready = True
        h.timer.fire()
        h.run()

        # Then
        assert h.vm.status == UpdateStatusModel(UpdateState.READY, _V10, failures=1)
        assert h.install_use_case.installs == []
        assert h.installs == 0

    @pytest.mark.parametrize('state', [UpdateState.READY, UpdateState.INSTALL_FAILED, UpdateState.AVAILABLE,
                                       UpdateState.DOWNLOADING, UpdateState.IDLE])
    def test_cancel_wait_without_waiting_changes_nothing(self, h: _Harness, state: UpdateState) -> None:
        """Fora da espera, desistir não mexe no estado."""
        # Given
        h.seed(state, _V10)

        # When
        h.vm.cancel_wait()

        # Then
        assert h.vm.status == UpdateStatusModel(state, _V10)

    def test_cancel_wait_while_installing_has_no_effect(self, h: _Harness) -> None:
        """Com o instalador já em curso não dá para desistir."""
        # Given
        h.seed(UpdateState.READY, _V10)
        h.vm.install()
        assert h.vm.status.state is UpdateState.INSTALLING

        # When
        h.vm.cancel_wait()
        h.run()

        # Then
        assert h.vm.status.state is UpdateState.INSTALLING
        assert h.install_use_case.installs == [_V10]

    def test_double_click_while_waiting_installs_once(self, h: _Harness) -> None:
        """Dois cliques na espera não agendam duas instalações."""
        # Given
        h.seed(UpdateState.READY, _V10)
        h.busy.ready = False
        h.vm.install()
        h.vm.install()
        h.busy.ready = True

        # When
        while h.timer.scheduled:
            h.timer.fire()
        h.run()

        # Then
        assert h.install_use_case.installs == [_V10]
        assert h.installs == 1

    def test_does_not_check_or_download_while_waiting(self, h: _Harness) -> None:
        """Na espera, verificar e baixar são ignorados."""
        # Given
        h.seed(UpdateState.READY, _V10)
        h.busy.ready = False
        h.vm.install()
        h.use_case.check_results.append(_found(_V11))

        # When
        h.vm.check()
        h.vm.start()
        h.vm.download()
        h.run()

        # Then
        assert h.vm.status == UpdateStatusModel(UpdateState.WAITING, _V10)
        assert h.use_case.check_results == [_found(_V11)]
        assert h.use_case.downloads == []


class TestUpdatesViewModelAcceptOffer:
    def test_ready_version_is_installed(self, h: _Harness) -> None:
        """Aceitar com a versão já baixada instala, sem baixar de novo."""
        # Given
        h.seed(UpdateState.READY, _V10)

        # When
        h.vm.accept_offer()
        h.run()

        # Then
        assert h.install_use_case.installs == [_V10]
        assert h.use_case.downloads == []

    @pytest.mark.parametrize('state', [UpdateState.AVAILABLE, UpdateState.DOWNLOAD_FAILED, UpdateState.VERIFY_FAILED])
    def test_other_states_download(self, h: _Harness, state: UpdateState) -> None:
        """Aceitar com versão ainda por baixar baixa, sem instalar."""
        # Given
        h.seed(state, _V10)

        # When
        h.vm.accept_offer()
        h.run()

        # Then
        assert h.use_case.downloads == [_V10]
        assert h.install_use_case.installs == []

    @pytest.mark.parametrize('state', [UpdateState.IDLE, UpdateState.UP_TO_DATE, UpdateState.DOWNLOADING,
                                       UpdateState.INSTALLING])
    def test_without_anything_to_do_it_changes_nothing(self, h: _Harness, state: UpdateState) -> None:
        """Aceitar quando não há o que baixar nem instalar não mexe em nada."""
        # Given
        h.seed(state, _V10)

        # When
        h.vm.accept_offer()
        h.run()

        # Then
        assert h.vm.status == UpdateStatusModel(state, _V10)
        assert (h.use_case.downloads, h.install_use_case.installs) == ([], [])

    def test_waits_when_something_is_running(self, h: _Harness) -> None:
        """Aceitar a instalação com trabalho em andamento coloca em espera, sem instalar."""
        # Given
        h.seed(UpdateState.READY, _V10)
        h.busy.ready = False

        # When
        h.vm.accept_offer()
        h.run()

        # Then
        assert h.vm.status.state is UpdateState.WAITING
        assert h.install_use_case.installs == []


class TestUpdatesViewModelStatusSignal:
    def test_status_read_inside_the_slot_is_the_emitted_one(self, h: _Harness) -> None:
        """Quem lê `status` dentro do slot vê o valor que acabou de ser emitido."""
        # Given
        h.seed(UpdateState.AVAILABLE, _V10)
        h.use_case.download_progress = [50, 100]

        # When
        h.vm.download()
        h.run()

        # Then
        assert len(h.seen_in_slot) >= 2
        assert all(emitted == read for emitted, read in h.seen_in_slot)

    def test_checking_keeps_the_release_and_the_failures(self, h: _Harness) -> None:
        """Enquanto verifica, a tela ainda vê a release e a conta de falhas."""
        # Given
        h.seed(UpdateState.DOWNLOAD_FAILED, _V10, failures=2)
        h.use_case.check_results.append(_found(_V10))

        # When
        h.vm.check()

        # Then
        assert h.vm.status == UpdateStatusModel(UpdateState.CHECKING, _V10, failures=2)

    def test_last_check_comes_from_the_use_case(self, h: _Harness) -> None:
        """A data mostrada é a que o use case tem salva, e muda quando ela muda."""
        # Given
        first = datetime(2026, 3, 5, 10, 20, tzinfo=UTC)
        second = datetime(2026, 4, 6, 11, 30, tzinfo=UTC)

        # When
        h.use_case.saved_last_check = first
        before = h.vm.last_check()
        h.use_case.saved_last_check = second
        after = h.vm.last_check()

        # Then
        assert (before, after) == (first, second)

    def test_last_check_without_saved_value_is_none(self, h: _Harness) -> None:
        """Sem verificação salva não há data."""
        # When
        moment = h.vm.last_check()

        # Then
        assert moment is None


    def test_each_change_is_announced(self, h: _Harness) -> None:
        """Quem abre uma tela depois acompanha cada mudança: CHECKING e depois o resultado."""
        # Given
        h.use_case.check_results.append(_found(_V10))

        # When
        h.vm.check()
        h.run()

        # Then
        assert [s.state for s in h.statuses] == [UpdateState.CHECKING, UpdateState.AVAILABLE]


class TestUpdatesViewModelPendingInstall:
    def _pending(self, h: _Harness, monkeypatch: pytest.MonkeyPatch, running: str) -> list[ErrorModel]:
        monkeypatch.setattr(pending_module, 'APP_INFO', fake_app_info('6.9.0'))
        h.vm.pending_install.record(_V10)
        monkeypatch.setattr(pending_module, 'APP_INFO', fake_app_info(running))
        later = time.time() + 3600
        monkeypatch.setattr(pending_module, 'time', SimpleNamespace(time=lambda: later))
        errors: list[ErrorModel] = []
        h.signals.install_not_applied.connect(errors.append)
        return errors

    def test_old_version_after_install_logs_the_failure_and_warns(
        self, h: _Harness, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """O instalador rodou mas o app abriu na versão de antes: log e aviso com o caminho do registro."""
        # Given
        log = spy_log(monkeypatch)
        errors = self._pending(h, monkeypatch, '6.9.0')

        # When
        h.vm.start()

        # Then
        assert [event for event, _ in log.calls] == [FeatureEvents.INSTALL_NOT_APPLIED]
        assert [e.code for e in errors] == ['UPD001']
        assert 'update-install.log' in errors[0].user_message
        assert not (DATA_DIR / INSTALL_PENDING_NAME).exists()

    def test_new_version_after_install_logs_the_success_without_warning(
        self, h: _Harness, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """App em outra versão: sucesso registrado, nenhum aviso, marca apagada."""
        # Given
        log = spy_log(monkeypatch)
        errors = self._pending(h, monkeypatch, '6.10.0')

        # When
        h.vm.start()

        # Then
        assert [event for event, _ in log.calls] == [FeatureEvents.INSTALL_APPLIED]
        assert errors == []
        assert not (DATA_DIR / INSTALL_PENDING_NAME).exists()

    def test_no_marker_logs_nothing(self, h: _Harness, monkeypatch: pytest.MonkeyPatch) -> None:
        """Abertura normal: nada registrado nem avisado."""
        # Given
        log = spy_log(monkeypatch)
        errors: list[ErrorModel] = []
        h.signals.install_not_applied.connect(errors.append)

        # When
        h.vm.start()

        # Then
        assert (log.calls, errors) == ([], [])
