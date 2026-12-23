"""`AuthRepository`: certificado da service account e dados da Meta que vêm no mesmo arquivo.

Cenários de `configure`:
- arquivo válido: o backend recebe a credencial sem o bloco do app, e a credencial guardada e o
  nome do arquivo são os mesmos do arquivo;
- arquivo que não é JSON, JSON em outra codificação (latin-1 com acento) ou JSON que não é um objeto:
  AUTH003, sem chamar o backend nem salvar; JSON UTF-8 com acento é salvo intacto;
- backend recusa com DS04 ou DS05: AUTH003 com a mensagem do backend, nada salvo;
- outra falha do backend mantém o próprio erro (código do backend, ou HTTP<status> sem JSON), nada salvo;
- Meta no arquivo: token, dataset e código de teste salvos (código vazio ou ausente vira nulo);
- bloco da Meta inválido (não é objeto, token ou dataset ausente, vazio ou só espaços): AUTH002 sem
  chamar o backend nem salvar nada, nem do certificado;
- bloco do app que não é objeto: AUTH002;
- dataset numérico no arquivo é aceito e guardado como veio;
- arquivo sem bloco do app, ou com bloco sem Meta: nada da Meta é salvo, e os dados da Meta do
  certificado anterior são apagados;
- falha com certificado, nome do arquivo e Meta já guardados (arquivo ruim, recusa DS04 e DS05, outro
  erro do backend, Meta inválida): tudo continua como estava.

Cenários de `pre_login`, `read_credentials`, `read_credentials_file_name` e `clear`:
- pré-login sem credencial: AUTH001 e nenhuma chamada; com credencial: reenvia com a planilha dada;
- sem nada salvo, as leituras devolvem nulo;
- limpar remove certificado, nome do arquivo e dados da Meta, mantém as planilhas e avisa o backend
  só quando havia certificado.

Cenários de `connect_meta` e `disconnect_meta`:
- credencial guardada, inclusive com dataset numérico: vai num `PUT /meta`, com o dataset em texto;
- sem token ou sem dataset: nenhuma chamada, e a resposta diz que não há credencial;
- recusa do backend chega como o erro dele;
- desconectar chama `DELETE /meta` e mantém o que está guardado no app.

Fora deste arquivo: o storage por trás (core/storage) e a sessão (use cases).
"""

import json
from pathlib import Path

import pytest

from maria_cacau.core import session
from maria_cacau.core.environment import DATA_DIR
from maria_cacau.core.error import ErrorModel
from maria_cacau.core.network import HTTPMethod
from maria_cacau.core.storage import CacheStorage, SecurityStorage, StorageKey
from maria_cacau.features.auth.data.repository import AuthRepository
from maria_cacau.features.auth.domain.errors import (
    InvalidCertificateFileError,
    InvalidMetaCredentialsError,
    NoCachedCredentialsError,
)
from tests.mocks.settings import (
    ACCOUNT,
    BackendSpy,
    install_backend,
    service_account,
    write_bytes,
    write_json,
)

_USER_MESSAGE_INVALID = "Dados inválidos. Confirme se o arquivo está correto e tente novamente."


@pytest.fixture
def backend() -> BackendSpy:
    return install_backend()


def _saved_credentials() -> str | None:
    return SecurityStorage().retrieve(StorageKey.GOOGLE_CREDENTIALS)


def _saved_meta() -> tuple[str | None, object]:
    return (
        SecurityStorage().retrieve(StorageKey.META_ACCESS_TOKEN),
        CacheStorage(DATA_DIR).retrieve(StorageKey.META_SETTINGS),
    )


def _nothing_saved() -> bool:
    return (
        _saved_credentials() is None
        and _saved_meta() == (None, None)
        and CacheStorage(DATA_DIR).retrieve(StorageKey.GOOGLE_CREDENTIALS_FILE) is None
    )


class TestAuthRepositoryConfigure:
    def test_valid_file_sends_credentials_without_the_app_block_and_saves_them(
        self, tmp_path: Path, backend: BackendSpy,
    ) -> None:
        """A credencial guardada é a do Google, sem o bloco do app; o nome do arquivo vai junto."""
        # Given
        original = service_account()
        path = write_json(tmp_path, "certificado.json", {**original, "maria_cacau": {}})

        # When
        AuthRepository().configure(path)

        # Then
        assert [(r.method, r.path, r.body) for r in backend.requests] == [
            (HTTPMethod.POST, "/auth", {"credentials": original, "sheet_id": None}),
        ]
        assert json.loads(_saved_credentials()) == original
        assert AuthRepository().read_credentials_file_name() == "certificado.json"

    @pytest.mark.parametrize("name", ["a.json", "outro-certificado.json"])
    def test_saves_the_name_of_the_chosen_file(
        self, tmp_path: Path, backend: BackendSpy, name: str,
    ) -> None:
        """O nome guardado é o do arquivo escolhido, sem a pasta."""
        # Given
        path = write_json(tmp_path, name, service_account())

        # When
        AuthRepository().configure(path)

        # Then
        assert AuthRepository().read_credentials_file_name() == name

    def test_file_that_is_not_json_is_refused(self, tmp_path: Path, backend: BackendSpy) -> None:
        """Texto qualquer vira AUTH003, sem backend e sem salvar."""
        # Given
        path = write_bytes(tmp_path, "c.json", b"this is not json")

        # When
        with pytest.raises(InvalidCertificateFileError) as error:
            AuthRepository().configure(path)

        # Then
        assert error.value.code == "AUTH003"
        assert error.value.user_message == _USER_MESSAGE_INVALID
        assert backend.requests == []
        assert _nothing_saved()

    def test_json_in_latin1_is_refused(self, tmp_path: Path, backend: BackendSpy) -> None:
        """JSON válido salvo em latin-1 com acento não é UTF-8: AUTH003, sem backend e sem salvar."""
        # Given
        content = '{"type": "service_account", "project_id": "café"}'.encode("latin-1")
        path = write_bytes(tmp_path, "c.json", content)

        # When
        with pytest.raises(InvalidCertificateFileError) as error:
            AuthRepository().configure(path)

        # Then
        assert error.value.code == "AUTH003"
        assert backend.requests == []
        assert _nothing_saved()

    def test_utf8_json_with_accent_is_saved_intact(self, tmp_path: Path, backend: BackendSpy) -> None:
        """O mesmo conteúdo em UTF-8 é aceito e o acento chega ao backend e ao storage."""
        # Given
        original = service_account(project_id="projeto-café")
        path = tmp_path / "c.json"
        path.write_bytes(json.dumps(original, ensure_ascii=False).encode("utf-8"))

        # When
        AuthRepository().configure(str(path))

        # Then
        assert backend.requests[0].body == {"credentials": original, "sheet_id": None}
        assert AuthRepository().read_credentials() == original

    @pytest.mark.parametrize("content", [[], [{"a": 1}], "texto", 12, None, True])
    def test_json_that_is_not_an_object_is_refused(
        self, tmp_path: Path, backend: BackendSpy, content: object,
    ) -> None:
        """Lista, texto, número, nulo e booleano são JSON válido, mas não um certificado."""
        # Given
        path = write_json(tmp_path, "c.json", content)

        # When
        with pytest.raises(InvalidCertificateFileError) as error:
            AuthRepository().configure(path)

        # Then
        assert error.value.code == "AUTH003"
        assert backend.requests == []
        assert _nothing_saved()

    @pytest.mark.parametrize("code", ["DS04", "DS05"])
    def test_backend_rejection_is_refused_and_nothing_is_saved(
        self, tmp_path: Path, backend: BackendSpy, code: str,
    ) -> None:
        """Recusa de credencial vira AUTH003 com a mensagem do backend; nada é salvo, nem a Meta."""
        # Given
        meta = {"meta": {"access_token": "token", "dataset_id": "123"}}
        path = write_json(tmp_path, "c.json", {**service_account(), "maria_cacau": meta})
        backend.answer(400, {"code": code, "user_message": "u", "dev_message": f"recusado {code}"})

        # When
        with pytest.raises(InvalidCertificateFileError) as error:
            AuthRepository().configure(path)

        # Then
        assert error.value.code == "AUTH003"
        assert error.value.user_message == _USER_MESSAGE_INVALID
        assert error.value.dev_message == f"recusado {code}"
        assert _nothing_saved()

    @pytest.mark.parametrize("code", ["DS03", "DS06", "NET"])
    def test_other_backend_error_keeps_its_own_code(
        self, tmp_path: Path, backend: BackendSpy, code: str,
    ) -> None:
        """Só DS04 e DS05 viram AUTH003; qualquer outro código segue com o que o backend mandou."""
        # Given
        path = write_json(tmp_path, "c.json", service_account())
        backend.answer(500, {"code": code, "user_message": "falhou", "dev_message": "detalhe"})

        # When
        with pytest.raises(ErrorModel) as error:
            AuthRepository().configure(path)

        # Then
        assert (error.value.code, error.value.user_message, error.value.dev_message) == (
            code, "falhou", "detalhe",
        )
        assert not isinstance(error.value, InvalidCertificateFileError)
        assert _nothing_saved()

    def test_backend_error_without_json_becomes_a_http_error(
        self, tmp_path: Path, backend: BackendSpy,
    ) -> None:
        """Resposta de erro sem JSON vira HTTP<status>, nada salvo."""
        # Given
        path = write_json(tmp_path, "c.json", service_account())
        backend.answer(502, b"<html>bad gateway</html>")

        # When
        with pytest.raises(ErrorModel) as error:
            AuthRepository().configure(path)

        # Then
        assert error.value.code == "HTTP502"
        assert _nothing_saved()


class TestAuthRepositoryConfigureMeta:
    def test_saves_the_meta_data_of_the_file(self, tmp_path: Path, backend: BackendSpy) -> None:
        """Token em segredo e dataset com código de teste no cache."""
        # Given
        block = {"meta": {"access_token": "tok-1", "dataset_id": "ds-1", "test_event_code": "TEST1"}}
        path = write_json(tmp_path, "c.json", {**service_account(), "maria_cacau": block})

        # When
        AuthRepository().configure(path)

        # Then
        assert _saved_meta() == (
            "tok-1", {"dataset_id": "ds-1", "test_event_code": "TEST1"},
        )

    @pytest.mark.parametrize("test_event_code", [{}, {"test_event_code": ""}, {"test_event_code": None}])
    def test_missing_or_empty_test_event_code_is_saved_as_null(
        self, tmp_path: Path, backend: BackendSpy, test_event_code: dict,
    ) -> None:
        """Sem código de teste, o dataset é guardado com código nulo."""
        # Given
        block = {"meta": {"access_token": "tok-2", "dataset_id": "ds-2", **test_event_code}}
        path = write_json(tmp_path, "c.json", {**service_account(), "maria_cacau": block})

        # When
        AuthRepository().configure(path)

        # Then
        assert _saved_meta() == ("tok-2", {"dataset_id": "ds-2", "test_event_code": None})

    @pytest.mark.parametrize("block", [{}, {"outra": 1}])
    def test_app_block_without_meta_saves_no_meta(
        self, tmp_path: Path, backend: BackendSpy, block: dict,
    ) -> None:
        """Bloco do app sem Meta só configura o certificado."""
        # Given
        path = write_json(tmp_path, "c.json", {**service_account(), "maria_cacau": block})

        # When
        AuthRepository().configure(path)

        # Then
        assert _saved_meta() == (None, None)
        assert _saved_credentials() is not None

    @pytest.mark.parametrize("dataset_id", [123456789012345, 987654321098765])
    def test_numeric_dataset_id_is_accepted_and_saved_as_it_came(
        self, tmp_path: Path, backend: BackendSpy, dataset_id: int,
    ) -> None:
        """Dataset escrito como número no arquivo vale e é guardado igual."""
        # Given
        block = {"meta": {"access_token": "tok-3", "dataset_id": dataset_id}}
        path = write_json(tmp_path, "c.json", {**service_account(), "maria_cacau": block})

        # When
        AuthRepository().configure(path)

        # Then
        assert _saved_meta() == ("tok-3", {"dataset_id": dataset_id, "test_event_code": None})

    @pytest.mark.parametrize("block", [5, 1.5, True, ["meta"], "meta"])
    def test_app_block_that_is_not_an_object_is_invalid_meta_crashing(
        self, tmp_path: Path, backend: BackendSpy, block: object,
    ) -> None:
        """Bloco do app que não é objeto deveria ser AUTH002, não uma exceção solta."""
        # Given
        path = write_json(tmp_path, "c.json", {**service_account(), "maria_cacau": block})

        # When
        with pytest.raises(InvalidMetaCredentialsError):
            AuthRepository().configure(path)

        # Then
        assert backend.requests == []
        assert _nothing_saved()

    @pytest.mark.parametrize("block", ["texto", [], ""])
    def test_app_block_that_is_not_an_object_is_invalid_meta_passing(
        self, tmp_path: Path, backend: BackendSpy, block: object,
    ) -> None:
        """Bloco do app que não é objeto deveria ser AUTH002, não ser ignorado."""
        # Given
        path = write_json(tmp_path, "c.json", {**service_account(), "maria_cacau": block})

        # When
        with pytest.raises(InvalidMetaCredentialsError):
            AuthRepository().configure(path)

        # Then
        assert _nothing_saved()

    def test_file_without_app_block_saves_no_meta(self, tmp_path: Path, backend: BackendSpy) -> None:
        """Arquivo comum só configura o certificado."""
        # Given
        path = write_json(tmp_path, "c.json", service_account())

        # When
        AuthRepository().configure(path)

        # Then
        assert _saved_meta() == (None, None)

    @pytest.mark.parametrize("meta", [
        None, "texto", 7, [], [{"access_token": "t", "dataset_id": "d"}],
        {},
        {"dataset_id": "d"},
        {"access_token": "t"},
        {"access_token": "", "dataset_id": "d"},
        {"access_token": "t", "dataset_id": ""},
        {"access_token": "   ", "dataset_id": "d"},
        {"access_token": "t", "dataset_id": "  \t"},
        {"access_token": None, "dataset_id": "d"},
        {"access_token": 123456, "dataset_id": "d"},
        {"access_token": "t", "dataset_id": None},
    ])
    def test_invalid_meta_block_saves_nothing(
        self, tmp_path: Path, backend: BackendSpy, meta: object,
    ) -> None:
        """Bloco da Meta inválido é AUTH002 antes do backend: nem o certificado é salvo."""
        # Given
        path = write_json(tmp_path, "c.json", {**service_account(), "maria_cacau": {"meta": meta}})

        # When
        with pytest.raises(InvalidMetaCredentialsError) as error:
            AuthRepository().configure(path)

        # Then
        assert error.value.code == "AUTH002"
        assert error.value.user_message == _USER_MESSAGE_INVALID
        assert backend.requests == []
        assert _nothing_saved()


class TestAuthRepositoryConfigureOverExistingCertificate:
    @pytest.mark.parametrize("extra", [
        {}, {"maria_cacau": {}}, {"maria_cacau": {"outra": 1}},
    ], ids=["no-app-block", "empty-app-block", "app-block-without-meta"])
    def test_new_certificate_without_meta_clears_the_previous_meta(
        self, tmp_path: Path, backend: BackendSpy, extra: dict,
    ) -> None:
        """O certificado novo substitui o antigo por inteiro: sem Meta no arquivo, a anterior sai."""
        # Given
        new = service_account(client_email="novo@x.example")
        block = {"meta": {"access_token": "tok-antigo", "dataset_id": "ds-antigo"}}
        AuthRepository().configure(write_json(tmp_path, "antigo.json", {**service_account(), "maria_cacau": block}))

        # When
        AuthRepository().configure(write_json(tmp_path, "novo.json", {**new, **extra}))

        # Then
        assert _saved_meta() == (None, None)
        assert AuthRepository().read_credentials() == new
        assert AuthRepository().read_credentials_file_name() == "novo.json"

    @pytest.mark.parametrize(("content", "status", "body"), [
        (b"isto nao e json", None, None),
        (b"[1, 2]", None, None),
        (json.dumps(service_account(client_email="novo@x.example")).encode(), 400,
         {"code": "DS04", "user_message": "u", "dev_message": "d"}),
        (json.dumps(service_account(client_email="novo@x.example")).encode(), 400,
         {"code": "DS05", "user_message": "u", "dev_message": "d"}),
        (json.dumps(service_account(client_email="novo@x.example")).encode(), 500,
         {"code": "NET", "user_message": "u", "dev_message": "d"}),
        (json.dumps({**service_account(client_email="novo@x.example"),
                     "maria_cacau": {"meta": {"access_token": "", "dataset_id": "ds-novo"}}}).encode(), None, None),
    ], ids=["not-json", "not-object", "DS04", "DS05", "other-error", "invalid-meta"])
    def test_failure_keeps_everything_that_was_saved(
        self, tmp_path: Path, backend: BackendSpy, content: bytes, status: int | None, body: dict | None,
    ) -> None:
        """Nova tentativa que falha não mexe no certificado, no nome do arquivo nem na Meta já salvos."""
        # Given
        old = service_account(client_email="antigo@x.example")
        block = {"meta": {"access_token": "tok-antigo", "dataset_id": "ds-antigo", "test_event_code": "T1"}}
        AuthRepository().configure(write_json(tmp_path, "antigo.json", {**old, "maria_cacau": block}))
        session.is_authenticated = True
        if status is not None:
            backend.answer(status, body)

        # When
        with pytest.raises(ErrorModel):
            AuthRepository().configure(write_bytes(tmp_path, "novo.json", content))

        # Then
        assert AuthRepository().read_credentials() == old
        assert AuthRepository().read_credentials_file_name() == "antigo.json"
        assert _saved_meta() == ("tok-antigo", {"dataset_id": "ds-antigo", "test_event_code": "T1"})
        assert session.is_authenticated is True


class TestAuthRepositoryCredentials:
    def test_pre_login_without_credentials_fails_without_calling_the_backend(
        self, backend: BackendSpy,
    ) -> None:
        """Sem certificado salvo não há o que reenviar: AUTH001."""
        # When
        with pytest.raises(NoCachedCredentialsError) as error:
            AuthRepository().pre_login("sheet-1")

        # Then
        assert error.value.code == "AUTH001"
        assert error.value.user_message == "Credenciais não configuradas."
        assert backend.requests == []

    @pytest.mark.parametrize("sheet_id", ["sheet-1", "outra-planilha", None])
    def test_pre_login_resends_the_saved_credentials_with_the_sheet(
        self, tmp_path: Path, backend: BackendSpy, sheet_id: str | None,
    ) -> None:
        """O backend recebe a credencial guardada e a planilha dada."""
        # Given
        original = service_account()
        AuthRepository().configure(write_json(tmp_path, "c.json", original))
        backend.requests.clear()

        # When
        AuthRepository().pre_login(sheet_id)

        # Then
        assert [(r.method, r.path, r.body) for r in backend.requests] == [
            (HTTPMethod.POST, "/auth", {"credentials": original, "sheet_id": sheet_id}),
        ]

    def test_reads_return_none_when_nothing_is_saved(self, backend: BackendSpy) -> None:
        """Sem configuração, nem credencial nem nome de arquivo."""
        # When / Then
        assert AuthRepository().read_credentials() is None
        assert AuthRepository().read_credentials_file_name() is None

    def test_read_credentials_returns_the_saved_object(self, tmp_path: Path, backend: BackendSpy) -> None:
        """A leitura devolve o objeto configurado."""
        # Given
        AuthRepository().configure(write_json(tmp_path, "c.json", service_account(project_id="p-9")))

        # When
        credentials = AuthRepository().read_credentials()

        # Then
        assert credentials == {
            "type": "service_account", "client_email": ACCOUNT,
            "private_key": "fake-key", "project_id": "p-9",
        }


class TestAuthRepositoryClear:
    def test_clear_removes_the_certificate_and_keeps_the_sheets(
        self, tmp_path: Path, backend: BackendSpy,
    ) -> None:
        """Tudo do certificado some, inclusive a Meta; planilhas e a em uso ficam."""
        # Given
        block = {"meta": {"access_token": "tok", "dataset_id": "ds"}}
        AuthRepository().configure(write_json(tmp_path, "c.json", {**service_account(), "maria_cacau": block}))
        cache = CacheStorage(DATA_DIR)
        cache.save([{"nome": "Pedidos", "sheet_id": "s1"}], StorageKey.SHEETS)
        cache.save("s1", StorageKey.ACTIVE_SHEET)
        backend.requests.clear()

        # When
        removed = AuthRepository().clear()

        # Then
        assert removed is True
        assert _nothing_saved()
        assert cache.retrieve(StorageKey.SHEETS) == [{"nome": "Pedidos", "sheet_id": "s1"}]
        assert cache.retrieve(StorageKey.ACTIVE_SHEET) == "s1"
        assert backend.calls() == [(HTTPMethod.DELETE, "/auth")]

    def test_clear_without_certificate_does_not_call_the_backend(self, backend: BackendSpy) -> None:
        """Sem certificado salvo, nada a desautenticar."""
        # When
        removed = AuthRepository().clear()

        # Then
        assert removed is False
        assert backend.requests == []

    def test_clear_removes_leftover_meta_even_without_certificate(self, backend: BackendSpy) -> None:
        """Dados da Meta que sobraram saem mesmo sem certificado, sem avisar o backend."""
        # Given
        SecurityStorage().save("tok", StorageKey.META_ACCESS_TOKEN)
        CacheStorage(DATA_DIR).save({"dataset_id": "ds"}, StorageKey.META_SETTINGS)

        # When
        removed = AuthRepository().clear()

        # Then
        assert removed is False
        assert _saved_meta() == (None, None)
        assert backend.requests == []


def _save_meta(token: str | None, settings: dict | None) -> None:
    if token is not None:
        SecurityStorage().save(token, StorageKey.META_ACCESS_TOKEN)
    if settings is not None:
        CacheStorage(DATA_DIR).save(settings, StorageKey.META_SETTINGS)


class TestAuthRepositoryMeta:
    @pytest.mark.parametrize(("settings", "sent"), [
        ({"dataset_id": "ds", "test_event_code": "TEST1"}, {"dataset_id": "ds", "test_event_code": "TEST1"}),
        ({"dataset_id": 123, "test_event_code": None}, {"dataset_id": "123", "test_event_code": None}),
        ({"dataset_id": "ds"}, {"dataset_id": "ds", "test_event_code": None}),
    ])
    def test_connect_sends_the_saved_credentials(self, backend: BackendSpy, settings: dict, sent: dict) -> None:
        """O backend só aceita dataset em texto; o arquivo do certificado também aceita número."""
        # Given
        _save_meta("tok", settings)

        # When
        connected = AuthRepository().connect_meta()

        # Then
        assert connected is True
        assert [(r.method, r.path, r.body) for r in backend.requests] == [
            (HTTPMethod.PUT, "/meta", {"access_token": "tok", "settings": sent}),
        ]

    @pytest.mark.parametrize(("token", "settings"), [
        (None, None), (None, {"dataset_id": "ds"}), ("tok", None), ("tok", {"dataset_id": ""}),
    ])
    def test_connect_without_credentials_does_not_call_the_backend(
        self, backend: BackendSpy, token: str | None, settings: dict | None,
    ) -> None:
        # Given
        _save_meta(token, settings)

        # When
        connected = AuthRepository().connect_meta()

        # Then
        assert connected is False
        assert backend.requests == []

    def test_connect_refused_raises_the_backend_error(self, backend: BackendSpy) -> None:
        # Given
        _save_meta("tok", {"dataset_id": "ds"})
        backend.answer(422, {"code": "DS04", "user_message": "u", "dev_message": "d"})

        # When / Then
        with pytest.raises(ErrorModel) as error:
            AuthRepository().connect_meta()
        assert error.value.code == "DS04"

    def test_disconnect_keeps_the_saved_credentials(self, backend: BackendSpy) -> None:
        # Given
        _save_meta("tok", {"dataset_id": "ds"})

        # When
        AuthRepository().disconnect_meta()

        # Then
        assert backend.calls() == [(HTTPMethod.DELETE, "/meta")]
        assert _saved_meta() == ("tok", {"dataset_id": "ds"})
