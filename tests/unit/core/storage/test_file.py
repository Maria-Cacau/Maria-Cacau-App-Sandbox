"""`FileStorage`: segredos em arquivos `.credential` da pasta de dados.

Cenários:
- salvar e ler devolve o mesmo texto, com acentos; chave nunca salva lê nulo;
- o nome do arquivo troca `/` e `\\` da chave, então a chave não sai da pasta;
- no sistema com permissões, o arquivo fica só do dono;
- apagar devolve verdadeiro se existia e falso se não;
- limpar tudo remove só os `.credential`;
- o arquivo grava `MC1:` + base64 da saída da cifra, sem o segredo em claro; ler decifra;
- arquivo antigo em texto puro é lido e regravado já no formato novo, com um log de migração;
- arquivo que não decifra (cifra falha, base64 inválido, bytes que não são texto) lê nulo, é
  mantido como estava e gera o log de falha; erro que não é de decifragem sobe;
- logs: `FILE_ENCRYPTED` a cada gravação com cifra real, `ENCRYPTION_UNAVAILABLE` uma vez só com a
  cifra identidade; nenhum log leva o valor do segredo;
- no Windows, com a cifra padrão, o arquivo nunca guarda o segredo em claro.

Fora deste arquivo: as cifras em si (test_cipher.py) e a escolha entre cofre e arquivo
(SecurityStorage).
"""

import base64
import stat
import sys

import pytest

from maria_cacau.core.environment import DATA_DIR
from maria_cacau.core.storage._cipher import PlainCipher
from maria_cacau.core.storage._events import StorageEvent
from maria_cacau.core.storage._file import FileStorage
from tests.mocks.cipher import ExplodingCipher, FixedOutputCipher, ReversingCipher
from tests.mocks.observability import spy_log

_FILE = DATA_DIR / "chave.credential"


class TestFileStorageSaveRetrieve:
    def test_roundtrip(self) -> None:
        """O texto lido é o salvo."""
        # Given
        storage = FileStorage()

        # When
        storage.save("segredo ç", "chave")

        # Then
        assert storage.retrieve("chave") == "segredo ç"

    def test_unknown_key_reads_none(self) -> None:
        """Chave nunca salva lê nulo."""
        # When / Then
        assert FileStorage().retrieve("nada") is None

    @pytest.mark.parametrize("key", ["a/b", "a\\b"])
    def test_separators_in_the_key_stay_inside_the_folder(self, key: str) -> None:
        """Barras viram `_` e o arquivo fica direto na pasta de dados."""
        # Given
        storage = FileStorage()

        # When
        storage.save("v", key)

        # Then
        assert (DATA_DIR / "a_b.credential").exists()
        assert storage.retrieve(key) == "v"

    @pytest.mark.skipif(sys.platform == "win32", reason="Windows não tem permissão de arquivo por dono")
    def test_file_is_owner_only(self) -> None:
        """Só o dono lê e escreve o arquivo do segredo."""
        # When
        FileStorage().save("v", "chave")

        # Then
        assert stat.S_IMODE((DATA_DIR / "chave.credential").stat().st_mode) == 0o600


class TestFileStorageDelete:
    def test_delete_existing_key(self) -> None:
        """Apagar o que existe devolve verdadeiro e a chave passa a ler nulo."""
        # Given
        storage = FileStorage()
        storage.save("v", "chave")

        # When
        deleted = storage.delete("chave")

        # Then
        assert deleted is True
        assert storage.retrieve("chave") is None

    def test_delete_missing_key(self) -> None:
        """Apagar o que não existe devolve falso."""
        # When / Then
        assert FileStorage().delete("nada") is False


class TestFileStorageCleanAll:
    def test_removes_only_credential_files(self) -> None:
        """Limpar tira os `.credential` e deixa o resto da pasta."""
        # Given
        storage = FileStorage()
        storage.save("a", "k1")
        storage.save("b", "k2")
        (DATA_DIR / "cache.json").write_text("1", encoding="utf-8")

        # When
        storage.clean_all()

        # Then
        assert sorted(path.name for path in DATA_DIR.iterdir() if path.name != "logs.log") == ["cache.json"]


class TestFileStorageEncryptedFormat:
    def test_file_holds_prefix_and_base64_of_the_cipher_output(self) -> None:
        """O arquivo é `MC1:` + base64 da saída da cifra, sem o segredo em claro."""
        # When
        FileStorage(ReversingCipher()).save("tok-123", "chave")

        # Then
        assert _FILE.read_bytes() == b"MC1:MzIxLWtvdCE="

    @pytest.mark.parametrize("secret", ["tok-123", "outro ção 98"])
    def test_retrieve_decrypts_what_was_saved(self, secret: str) -> None:
        """Ler devolve o segredo salvo, qualquer que seja ele."""
        # Given
        storage = FileStorage(ReversingCipher())
        storage.save(secret, "chave")

        # When / Then
        assert storage.retrieve("chave") == secret
        assert secret.encode("utf-8") not in _FILE.read_bytes()

    def test_retrieve_reads_a_file_written_by_another_instance(self) -> None:
        """O formato é o do arquivo: outra instância com a mesma cifra lê."""
        # Given
        FileStorage(ReversingCipher()).save("tok-123", "chave")

        # When / Then
        assert FileStorage(ReversingCipher()).retrieve("chave") == "tok-123"


class TestFileStorageLegacyMigration:
    @pytest.mark.parametrize("secret", ["tok-123", "legado ç 77"])
    def test_plaintext_file_is_returned_and_rewritten_encrypted(self, secret: str) -> None:
        """Arquivo sem prefixo devolve o texto e fica cifrado no disco."""
        # Given
        _FILE.write_bytes(secret.encode("utf-8"))
        storage = FileStorage(ReversingCipher())

        # When
        value = storage.retrieve("chave")

        # Then
        assert value == secret
        assert _FILE.read_bytes().startswith(b"MC1:")
        assert secret.encode("utf-8") not in _FILE.read_bytes()
        assert storage.retrieve("chave") == secret

    def test_migration_is_logged_once_without_the_secret(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Migrar loga o evento com a chave; a segunda leitura já não migra."""
        # Given
        _FILE.write_bytes(b"tok-123")
        storage = FileStorage(ReversingCipher())
        spy = spy_log(monkeypatch)

        # When
        storage.retrieve("chave")
        storage.retrieve("chave")

        # Then
        assert spy.calls == [
            (StorageEvent.FILE_ENCRYPTED, {"key": "chave"}),
            (StorageEvent.LEGACY_MIGRATED, {"key": "chave"}),
        ]


class TestFileStorageDecryptFailure:
    @pytest.mark.parametrize(
        "cipher",
        [
            ExplodingCipher(OSError("outro usuário")),
            ExplodingCipher(ValueError("inválido")),
            FixedOutputCipher(b"\xff\xfe"),
        ],
        ids=["os-error", "value-error", "not-utf8"],
    )
    def test_undecryptable_file_reads_none_and_is_kept(
        self, cipher: object, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Se não decifra, lê nulo, loga a falha e o arquivo segue igual."""
        # Given
        _FILE.write_bytes(b"MC1:MzIxLWtvdCE=")
        spy = spy_log(monkeypatch)

        # When
        value = FileStorage(cipher).retrieve("chave")  # type: ignore[arg-type]

        # Then
        assert value is None
        assert _FILE.read_bytes() == b"MC1:MzIxLWtvdCE="
        assert spy.calls == [(StorageEvent.DECRYPT_FAILED, {"key": "chave"})]

    def test_invalid_base64_reads_none_and_is_kept(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Conteúdo depois do prefixo que não é base64 lê nulo e o arquivo fica."""
        # Given
        _FILE.write_bytes(b"MC1:abc")
        spy = spy_log(monkeypatch)

        # When
        value = FileStorage(ReversingCipher()).retrieve("chave")

        # Then
        assert value is None
        assert _FILE.read_bytes() == b"MC1:abc"
        assert spy.events == [StorageEvent.DECRYPT_FAILED]

    def test_cipher_error_outside_decryption_errors_propagates(self) -> None:
        """Só `OSError` e `ValueError` viram nulo: outro erro não é engolido."""
        # Given
        _FILE.write_bytes(b"MC1:MzIxLWtvdCE=")

        # When / Then
        with pytest.raises(RuntimeError):
            FileStorage(ExplodingCipher(RuntimeError("bug"))).retrieve("chave")


class TestFileStorageLogs:
    def test_each_save_with_a_real_cipher_logs_file_encrypted(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Cada gravação cifrada loga com a chave, sem o segredo."""
        # Given
        storage = FileStorage(ReversingCipher())
        spy = spy_log(monkeypatch)

        # When
        storage.save("tok-123", "k1")
        storage.save("tok-456", "k2")

        # Then
        assert spy.calls == [
            (StorageEvent.FILE_ENCRYPTED, {"key": "k1"}),
            (StorageEvent.FILE_ENCRYPTED, {"key": "k2"}),
        ]
        assert "tok-" not in repr(spy.calls)

    def test_plain_cipher_warns_once_per_instance(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Sem cifra de verdade o aviso sai uma vez só e não há `FILE_ENCRYPTED`."""
        # Given
        storage = FileStorage(PlainCipher())
        spy = spy_log(monkeypatch)

        # When
        storage.save("tok-123", "k1")
        storage.save("tok-456", "k2")

        # Then
        assert spy.calls == [(StorageEvent.ENCRYPTION_UNAVAILABLE, {"key": "k1"})]

    def test_a_new_instance_warns_again(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """O aviso é por instância: uma nova avisa de novo."""
        # Given
        spy = spy_log(monkeypatch)

        # When
        FileStorage(PlainCipher()).save("a", "k1")
        FileStorage(PlainCipher()).save("b", "k2")

        # Then
        assert spy.events == [StorageEvent.ENCRYPTION_UNAVAILABLE] * 2


@pytest.mark.skipif(sys.platform != "win32", reason="cifra padrão só protege no Windows")
class TestFileStorageDefaultCipherOnWindows:
    @pytest.mark.parametrize("secret", ["tok-123", "outro ção 98"])
    def test_saved_file_never_holds_the_secret(self, secret: str) -> None:
        """Com a cifra padrão o arquivo não tem o segredo, nem em base64, e ainda lê de volta."""
        # Given
        storage = FileStorage()

        # When
        storage.save(secret, "chave")

        # Then
        raw = _FILE.read_bytes()
        assert raw.startswith(b"MC1:")
        assert secret.encode("utf-8") not in raw
        assert base64.b64encode(secret.encode("utf-8")) not in raw
        assert storage.retrieve("chave") == secret
