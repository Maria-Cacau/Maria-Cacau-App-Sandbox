from dataclasses import dataclass


@dataclass(frozen=True)
class MetaCredentials:
    access_token: str
    dataset_id: str
    test_event_code: str | None = None


class MetaSession:
    def __init__(self) -> None:
        self._credentials: MetaCredentials | None = None

    def set(self, credentials: MetaCredentials) -> None:
        self._credentials = credentials

    def clear(self) -> None:
        self._credentials = None

    def current(self) -> MetaCredentials | None:
        return self._credentials


meta_session = MetaSession()
