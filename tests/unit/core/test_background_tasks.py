"""`core/background_tasks.py`: tarefas em segundo plano e a conta do que está em andamento no app.

Cenários:
- executa uma tarefa por vez, na ordem enviada, com argumentos, e o `Future` devolve o resultado;
- sem tarefa está livre; ocupado com tarefa rodando e com tarefa só na fila; livre quando a última
  termina, inclusive quando ela levanta exceção;
- `submit` recusado depois do `shutdown` não deixa a instância ocupada;
- toda instância entra sozinha na conta; uma ocupada basta para `all_finished` ser falso, em qualquer
  posição; volta a ser verdadeiro quando ela termina;
- instância descartada (mesmo ocupada) sai da conta; sem nenhuma instância é verdadeiro.

Fora deste arquivo: o que cada feature executa (testes dos viewmodels).
O registro de classe é trocado por um vazio em cada teste: as instâncias do resto do app não entram.
"""

import gc
import threading
from collections.abc import Iterator

import pytest

from maria_cacau.core.background_tasks import BackgroundTasks


@pytest.fixture(autouse=True)
def isolated_registry(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(BackgroundTasks, '_instances', type(BackgroundTasks._instances)())


@pytest.fixture
def tasks() -> Iterator[BackgroundTasks]:
    pool = BackgroundTasks()
    yield pool
    pool.shutdown(wait=True)


class _Gate:
    """Tarefa que só termina quando o teste libera; avisa quando começou a rodar."""

    def __init__(self) -> None:
        self.started = threading.Event()
        self.release = threading.Event()

    def __call__(self) -> str:
        self.started.set()
        self.release.wait(timeout=3)
        return 'done'


class _AlwaysBusy(BackgroundTasks):
    @property
    def is_finished(self) -> bool:
        return False


class TestBackgroundTasksExecution:
    def test_runs_in_order_with_arguments_and_returns_the_result(self, tasks: BackgroundTasks) -> None:
        """Uma por vez, na ordem enviada, com argumentos, e o `Future` devolve o resultado."""
        # Given
        seen: list[int] = []

        def work(number: int, *, factor: int) -> int:
            seen.append(number)
            return number * factor

        # When
        futures = [tasks.submit(work, n, factor=10) for n in (1, 2, 3)]
        results = [future.result(timeout=3) for future in futures]

        # Then
        assert (seen, results) == ([1, 2, 3], [10, 20, 30])

    def test_runs_one_task_at_a_time(self, tasks: BackgroundTasks) -> None:
        """A segunda só começa depois que a primeira termina."""
        # Given
        first, second = _Gate(), _Gate()
        tasks.submit(first)
        tasks.submit(second)
        first.started.wait(timeout=3)

        # When
        second_started_early = second.started.wait(timeout=0.1)
        first.release.set()
        second_started_late = second.started.wait(timeout=3)
        second.release.set()

        # Then
        assert (second_started_early, second_started_late) == (False, True)


class TestBackgroundTasksIsFinished:
    def test_without_tasks_is_finished(self, tasks: BackgroundTasks) -> None:
        """Recém-criado, está livre."""
        # When
        finished = tasks.is_finished

        # Then
        assert finished is True

    def test_running_task_makes_it_busy(self, tasks: BackgroundTasks) -> None:
        """Enquanto a tarefa roda, está ocupado; ao terminar, livre."""
        # Given
        gate = _Gate()
        tasks.submit(gate)
        gate.started.wait(timeout=3)

        # When
        during = tasks.is_finished
        gate.release.set()
        tasks.shutdown(wait=True)

        # Then
        assert (during, tasks.is_finished) == (False, True)

    def test_queued_task_keeps_it_busy_after_the_first_finishes(self, tasks: BackgroundTasks) -> None:
        """Com uma tarefa na fila atrás da que roda, só fica livre depois da segunda."""
        # Given
        first, second = _Gate(), _Gate()
        tasks.submit(first)
        tasks.submit(second)
        first.started.wait(timeout=3)

        # When
        queued = tasks.is_finished
        first.release.set()
        second.started.wait(timeout=3)
        after_first = tasks.is_finished
        second.release.set()
        tasks.shutdown(wait=True)

        # Then
        assert (queued, after_first, tasks.is_finished) == (False, False, True)

    def test_exception_in_the_task_frees_it(self, tasks: BackgroundTasks) -> None:
        """Tarefa que levanta exceção também libera."""
        # Given
        def explode() -> None:
            raise ValueError('falhou')

        future = tasks.submit(explode)

        # When
        tasks.shutdown(wait=True)

        # Then
        assert tasks.is_finished is True
        assert isinstance(future.exception(), ValueError)

    def test_submit_after_shutdown_is_refused_and_leaves_it_finished(self) -> None:
        """Recusado, não conta como pendente: o app não espera uma tarefa que não existe."""
        # Given
        pool = BackgroundTasks()
        pool.shutdown(wait=True)

        # When / Then
        with pytest.raises(RuntimeError):
            pool.submit(lambda: None)
        assert pool.is_finished is True


class TestBackgroundTasksAllFinished:
    def test_without_instances_is_true(self) -> None:
        """Nenhuma instância, nada a esperar."""
        # When
        finished = BackgroundTasks.all_finished()

        # Then
        assert finished is True

    def test_new_instance_enters_the_count_by_itself(self, tasks: BackgroundTasks) -> None:
        """Quem cria a instância não precisa cadastrá-la: a tarefa dela já conta."""
        # Given
        gate = _Gate()
        tasks.submit(gate)
        gate.started.wait(timeout=3)

        # When
        during = BackgroundTasks.all_finished()
        gate.release.set()
        tasks.shutdown(wait=True)

        # Then
        assert (during, BackgroundTasks.all_finished()) == (False, True)

    @pytest.mark.parametrize('busy_index', [0, 1, 2])
    def test_one_busy_instance_is_enough(self, busy_index: int) -> None:
        """Uma ocupada, em qualquer posição, basta para não estar tudo terminado."""
        # Given
        pools = [BackgroundTasks() for _ in range(3)]
        gate = _Gate()
        pools[busy_index].submit(gate)
        gate.started.wait(timeout=3)

        # When
        during = BackgroundTasks.all_finished()
        gate.release.set()
        for pool in pools:
            pool.shutdown(wait=True)

        # Then
        assert (during, BackgroundTasks.all_finished()) == (False, True)

    def test_all_idle_instances_are_finished(self) -> None:
        """Várias instâncias livres: tudo terminado."""
        # Given
        pools = [BackgroundTasks() for _ in range(3)]

        # When
        finished = BackgroundTasks.all_finished()

        # Then
        assert finished is True
        for pool in pools:
            pool.shutdown(wait=True)

    def test_discarded_instance_leaves_the_count(self) -> None:
        """Instância descartada, mesmo se estivesse ocupada, não segura mais o fechamento."""
        # Given
        stuck = _AlwaysBusy()
        before = BackgroundTasks.all_finished()

        # When
        stuck.shutdown(wait=True)
        del stuck
        gc.collect()

        # Then
        assert before is False
        assert BackgroundTasks.all_finished() is True
