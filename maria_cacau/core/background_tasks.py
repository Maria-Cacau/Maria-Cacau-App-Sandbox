"""Trabalho em segundo plano do app."""

import threading
from concurrent.futures import Future, ThreadPoolExecutor
from typing import ClassVar, override
from weakref import WeakSet


class BackgroundTasks(ThreadPoolExecutor):
    """Executa uma tarefa por vez e entra sozinho na conta do que está em andamento no app.

    Quem precisa fechar o app pergunta `BackgroundTasks.all_finished()`, sem conhecer as features."""

    _instances: ClassVar[WeakSet['BackgroundTasks']] = WeakSet()

    def __init__(self) -> None:
        super().__init__(max_workers=1)
        self._pending = 0
        self._pending_lock = threading.Lock()
        BackgroundTasks._instances.add(self)

    @classmethod
    def all_finished(cls) -> bool:
        """Verdadeiro quando nenhuma feature tem tarefa na fila ou rodando."""
        return all(tasks.is_finished for tasks in list(cls._instances))

    @property
    def is_finished(self) -> bool:
        with self._pending_lock:
            return self._pending == 0

    @override
    def submit(self, fn, /, *args, **kwargs) -> Future:
        with self._pending_lock:
            self._pending += 1
        try:
            future = super().submit(fn, *args, **kwargs)
        except BaseException:
            self._finish()
            raise
        future.add_done_callback(self._finish)
        return future

    def _finish(self, _: Future | None = None) -> None:
        with self._pending_lock:
            self._pending -= 1
