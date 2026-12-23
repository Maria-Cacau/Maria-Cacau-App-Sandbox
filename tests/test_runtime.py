"""`_Runtime`: ambiente e observador que o app entrega ao back ao criar o `BackendServer`.

Cenários:
- runtime novo: ambiente de produção e observador que descarta tudo;
- `configure` troca ambiente e observador; eventos chegam ao observador dado, com os dados;
- observador ausente volta ao que descarta, sem levantar erro e sem entregar ao anterior;
- `BackendServer` configura o runtime: sem argumentos é produção e sem observador.

Fora deste arquivo: o que cada serviço registra (testes do serviço) e a escolha do cliente por ambiente
(testes dos repositórios).
"""

import pytest

from maria_cacau_backend import BackendServer, Environment
from maria_cacau_backend._runtime import AppEvent, _Runtime, runtime
from tests.mocks.observer import ObserverSpy


class TestRuntime:
    def test_new_runtime_is_production_with_silent_observer(self) -> None:
        """Sem configurar, o back age como produção e não registra nada em lugar nenhum."""
        # Given / When
        fresh = _Runtime()

        # Then
        assert fresh.environment is Environment.PROD
        assert fresh.observer.log(AppEvent.ERROR, detail="x") is None

    @pytest.mark.parametrize("environment", [Environment.PROD, Environment.TEST])
    def test_configure_sets_the_environment(self, environment: Environment) -> None:
        """O ambiente dado é o que fica."""
        # Given
        fresh = _Runtime()
        fresh.environment = (
            Environment.TEST if environment is Environment.PROD else Environment.PROD
        )

        # When
        fresh.configure(environment, None)

        # Then
        assert fresh.environment is environment

    def test_observer_receives_events_with_their_data(self) -> None:
        """O observador dado recebe o evento e os dados."""
        # Given
        spy = ObserverSpy()
        fresh = _Runtime()

        # When
        fresh.configure(Environment.TEST, spy)
        fresh.observer.log(AppEvent.ERROR, order="26512,1", reads=3)

        # Then
        assert spy.calls == [(AppEvent.ERROR, {"order": "26512,1", "reads": 3})]

    def test_configure_without_observer_drops_the_previous_one(self) -> None:
        """Sem observador, o anterior deixa de receber eventos."""
        # Given
        spy = ObserverSpy()
        fresh = _Runtime()
        fresh.configure(Environment.TEST, spy)

        # When
        fresh.configure(Environment.TEST, None)
        fresh.observer.log(AppEvent.ERROR, order="26512,1")

        # Then
        assert spy.calls == []


class TestRuntimeConfiguredByServer:
    def test_server_without_arguments_is_production_and_silent(
        self, observer: ObserverSpy
    ) -> None:
        """`BackendServer()` configura produção e descarta o observador de antes."""
        # When
        BackendServer()

        # Then
        assert runtime.environment is Environment.PROD
        runtime.observer.log(AppEvent.ERROR)
        assert observer.calls == []

    def test_server_passes_environment_and_observer(self) -> None:
        """Ambiente e observador do construtor chegam ao runtime."""
        # Given
        spy = ObserverSpy()

        # When
        BackendServer(Environment.TEST, spy)

        # Then
        assert runtime.environment is Environment.TEST
        assert runtime.observer is spy
