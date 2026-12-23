"""`AppCoordinator.launch`: a escolha entre o estado de teste e o real ao abrir o app.

Cenários:
- no ambiente de teste, o estado inicial falso é semeado uma vez antes de ligar o backend;
- em produção, nada é semeado: o app abre com o que o usuário já tem salvo;
- nos dois casos o backend é ligado à rede local e a janela é mostrada;
- o backend recebe o ambiente do app e o log dele;
- a inicialização é agendada uma vez, sem espera, e só depois de a janela aparecer.

Fora deste arquivo: a abertura da janela de verdade (testes de tela) e a inicialização (`AppInitUseCase`).
"""

import pytest
from maria_cacau_backend import Environment

from maria_cacau import testing
from maria_cacau.app import coordinator as coordinator_module
from maria_cacau.app.coordinator import AppCoordinator
from maria_cacau.core.environment import AppEnvironment
from maria_cacau.core.observability import observability


class WindowSpy:
    def __init__(self) -> None:
        self.shown = 0

    def show(self) -> None:
        self.shown += 1


class CallCounter:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def __call__(self, *args: object, **kwargs: object) -> "CallCounter":
        self.calls.append((args, kwargs))
        return self

    def singleShot(self, *args: object) -> None:
        self.calls.append((args, {}))


@pytest.fixture
def launched(monkeypatch: pytest.MonkeyPatch):
    seed = CallCounter()
    configure = CallCounter()
    monkeypatch.setattr(testing, "seed_storage", seed)
    monkeypatch.setattr(coordinator_module, "configure", configure)
    monkeypatch.setattr(coordinator_module, "LocalClient", CallCounter())
    monkeypatch.setattr(coordinator_module, "BackendServer", CallCounter())
    monkeypatch.setattr(coordinator_module, "QTimer", CallCounter())

    def run(environment: AppEnvironment) -> tuple[CallCounter, CallCounter, WindowSpy]:
        monkeypatch.setattr(coordinator_module, "ENVIRONMENT", environment)
        coordinator = AppCoordinator.__new__(AppCoordinator)
        window = WindowSpy()
        coordinator._window = window
        coordinator.launch()
        return seed, configure, window

    return run


class TimerSpy:
    def __init__(self, window: WindowSpy) -> None:
        self._window = window
        self.scheduled: list[tuple[int, object, int]] = []

    def singleShot(self, delay: int, callback: object) -> None:
        self.scheduled.append((delay, callback, self._window.shown))


class TestAppCoordinatorLaunch:
    def test_test_environment_seeds_the_fake_state(self, launched) -> None:
        """Em teste o estado inicial falso é semeado uma vez."""
        # When
        seed, configure, window = launched(AppEnvironment.TEST)

        # Then
        assert len(seed.calls) == 1
        assert len(configure.calls) == 1
        assert window.shown == 1

    def test_production_does_not_seed(self, launched) -> None:
        """Em produção nada é semeado: o storage do usuário não é tocado."""
        # When
        seed, configure, window = launched(AppEnvironment.PROD)

        # Then
        assert seed.calls == []
        assert len(configure.calls) == 1
        assert window.shown == 1

    @pytest.mark.parametrize("environment", list(AppEnvironment))
    def test_backend_gets_the_app_environment_and_log(
        self, launched, monkeypatch: pytest.MonkeyPatch, environment: AppEnvironment,
    ) -> None:
        """Ambiente errado faria um teste falar com o Google, ou a loja ver dado falso."""
        # Given
        server = CallCounter()
        monkeypatch.setattr(coordinator_module, "BackendServer", server)

        # When
        launched(environment)

        # Then
        assert server.calls == [((Environment(environment), observability), {})]

    def test_initialization_is_scheduled_after_the_window_is_shown(
        self, launched, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Sem o agendamento o app abre, mas nunca carrega o certificado e a planilha salvos."""
        # Given
        coordinator = AppCoordinator.__new__(AppCoordinator)
        window = WindowSpy()
        timer = TimerSpy(window)
        coordinator._window = window
        monkeypatch.setattr(coordinator_module, "QTimer", timer)

        # When
        coordinator.launch()

        # Then
        assert timer.scheduled == [(0, coordinator._on_launch, 1)]
