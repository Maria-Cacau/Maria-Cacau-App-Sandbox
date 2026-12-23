"""Viewmodels que fazem trabalho em segundo plano: a tarefa de cada um conta para o fechamento do app.

Cenários (summary, delivery, meta_conversion, auth, sheets):
- sem tarefa, a feature não segura o app (`all_finished` verdadeiro);
- com tarefa rodando em `tasks`, `all_finished` é falso; ao terminar, volta a ser verdadeiro.

Fora deste arquivo: o que cada viewmodel executa (testes de cada feature).
O registro de classe é trocado por um vazio em cada teste.
"""

import importlib
import threading
from collections.abc import Iterator

import pytest

from maria_cacau.core.background_tasks import BackgroundTasks

_VIEWMODELS = [
    ('maria_cacau.features.home.sub_features.summary.presentation.viewmodel', 'SummaryViewModel'),
    ('maria_cacau.features.home.sub_features.delivery.presentation.viewmodel', 'DeliveryViewModel'),
    ('maria_cacau.features.home.sub_features.meta_conversion.presentation.viewmodel', 'MetaConversionViewModel'),
    ('maria_cacau.features.auth.presentation.viewmodel', 'AuthViewModel'),
    ('maria_cacau.features.sheets.presentation.viewmodel', 'SheetsViewModel'),
]


@pytest.fixture(params=_VIEWMODELS, ids=[name for _, name in _VIEWMODELS])
def viewmodel(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> Iterator[object]:
    module_name, class_name = request.param
    monkeypatch.setattr(BackgroundTasks, '_instances', type(BackgroundTasks._instances)())
    built = getattr(importlib.import_module(module_name), class_name)()
    yield built
    built.tasks.shutdown(wait=True)


class TestViewModelBackgroundTasks:
    def test_idle_viewmodel_does_not_hold_the_app(self, viewmodel: object) -> None:
        """Sem tarefa, tudo terminado."""
        # When
        finished = BackgroundTasks.all_finished()

        # Then
        assert finished is True

    def test_its_running_task_counts(self, viewmodel: object) -> None:
        """A tarefa que o viewmodel roda segura o fechamento até terminar."""
        # Given
        started, release = threading.Event(), threading.Event()

        def task() -> None:
            started.set()
            release.wait(timeout=3)

        viewmodel.tasks.submit(task)
        started.wait(timeout=3)

        # When
        during = BackgroundTasks.all_finished()
        release.set()
        viewmodel.tasks.shutdown(wait=True)

        # Then
        assert (during, BackgroundTasks.all_finished()) == (False, True)
