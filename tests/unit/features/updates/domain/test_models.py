"""`domain/models.py`: versão comparada por número, progresso e quando o rodapé aparece.

Cenários:
- `parse_version` aceita só `N(.N)*` e recusa prefixo `v`, sufixo, vazio, espaço e segmento vazio;
- `is_newer_than` compara número a número (6.10.0 > 6.9.0), igual não é mais novo, tamanhos diferentes;
- `percent` fica entre 0 e 100, com tamanho zero ou sem release dando 0;
- `failure_text`: mensagem própria e distinta nos três estados de falha e `None` em todos os outros;
- `failed` só nos três estados de falha;
- `footer_visible`: falha e AVAILABLE aparecem só até a 1ª falha, DOWNLOADING e READY sempre,
  os demais estados nunca.

Fora deste arquivo: quando o estado muda (viewmodel).
"""

import pytest

from maria_cacau.assets import strings
from maria_cacau.features.updates.domain.models import (ReleaseModel,
                                                        UpdateState,
                                                        UpdateStatusModel,
                                                        parse_version)

_RELEASE = ReleaseModel('6.10.0', 'https://x', 'a' * 64, 200)


class TestParseVersion:
    @pytest.mark.parametrize(('text', 'expected'), [
        ('6', (6,)), ('6.10.0', (6, 10, 0)), ('10.20.30.40', (10, 20, 30, 40)),
    ])
    def test_numeric_segments(self, text: str, expected: tuple[int, ...]) -> None:
        """Cada segmento vira um inteiro, de qualquer largura."""
        # Given
        raw = text

        # When
        parsed = parse_version(raw)

        # Then
        assert parsed == expected

    @pytest.mark.parametrize('text', ['', 'v6.1.0', '6.1.0-beta', '6..1', '6.1.', '.6', ' 6.1', '6.1\n', '6.a'])
    def test_rejects_anything_else(self, text: str) -> None:
        """Só `N(.N)*`: o resto não tem ordem definida."""
        # When / Then
        with pytest.raises(ValueError):
            parse_version(text)


class TestReleaseIsNewerThan:
    @pytest.mark.parametrize(('release', 'installed', 'expected'), [
        ('6.10.0', '6.9.0', True),
        ('6.9.0', '6.10.0', False),
        ('7.0.0', '6.99.99', True),
        ('6.1.1', '6.1.0', True),
        ('6.1.0', '6.1.0', False),
        ('6.1', '6.1.0', False),
        ('6.1.0.1', '6.1.0', True),
        ('6.1.0', '6.1.0.1', False),
    ])
    def test_compares_by_number(self, release: str, installed: str, expected: bool) -> None:
        """6.10.0 é maior que 6.9.0; igual não conta como mais nova."""
        # Given
        model = ReleaseModel(release, 'https://x', 'a' * 64, 10)

        # When
        result = model.is_newer_than(installed)

        # Then
        assert result is expected

    def test_invalid_installed_version_raises(self) -> None:
        """Versão em execução ilegível não é tratada como antiga."""
        # When / Then
        with pytest.raises(ValueError):
            _RELEASE.is_newer_than('dev')


class TestUpdateStatusPercent:
    @pytest.mark.parametrize(('received', 'size', 'expected'), [
        (0, 200, 0), (1, 200, 0), (2, 200, 1), (50, 200, 25), (199, 200, 99),
        (200, 200, 100), (999, 200, 100), (-50, 200, 0),
    ])
    def test_stays_between_zero_and_one_hundred(self, received: int, size: int, expected: int) -> None:
        """Divisão inteira, sem passar de 100 nem ficar abaixo de 0."""
        # Given
        status = UpdateStatusModel(UpdateState.DOWNLOADING, ReleaseModel('6.10.0', 'u', 'a' * 64, size), received)

        # When
        percent = status.percent

        # Then
        assert percent == expected

    def test_without_release_is_zero(self) -> None:
        """Sem release não há tamanho para dividir."""
        # When
        percent = UpdateStatusModel(received=500).percent

        # Then
        assert percent == 0

    @pytest.mark.parametrize('size', [0, -10])
    def test_non_positive_size_is_zero(self, size: int) -> None:
        """Tamanho zero ou negativo não divide."""
        # Given
        status = UpdateStatusModel(release=ReleaseModel('6.10.0', 'u', 'a' * 64, size), received=500)

        # When
        percent = status.percent

        # Then
        assert percent == 0


class TestUpdateStateFailureText:
    @pytest.mark.parametrize(('state', 'text'), [
        (UpdateState.DOWNLOAD_FAILED, strings.UPDATES_FAILED_DOWNLOAD),
        (UpdateState.VERIFY_FAILED, strings.UPDATES_FAILED_VERIFY),
        (UpdateState.INSTALL_FAILED, strings.UPDATES_FAILED_INSTALL),
    ])
    def test_each_failure_state_has_its_own_message(self, state: UpdateState, text: str) -> None:
        """Cada falha tem a mensagem dela."""
        # When
        message = state.failure_text

        # Then
        assert message == text
        assert message

    def test_the_three_messages_differ(self) -> None:
        """Mensagens iguais esconderiam qual etapa falhou."""
        # Given
        texts = {UpdateState.DOWNLOAD_FAILED.failure_text, UpdateState.VERIFY_FAILED.failure_text,
                 UpdateState.INSTALL_FAILED.failure_text}

        # Then
        assert len(texts) == 3

    @pytest.mark.parametrize('state', [
        state for state in UpdateState
        if state not in {UpdateState.DOWNLOAD_FAILED, UpdateState.VERIFY_FAILED, UpdateState.INSTALL_FAILED}
    ])
    def test_every_other_state_has_none(self, state: UpdateState) -> None:
        """Fora das três falhas não há mensagem."""
        # When
        message = state.failure_text

        # Then
        assert message is None


class TestUpdateStatusFailed:
    @pytest.mark.parametrize('state', list(UpdateState))
    def test_only_the_three_failure_states(self, state: UpdateState) -> None:
        """Download, verificação e instalação falhadas contam como falha; o resto não."""
        # Given
        status = UpdateStatusModel(state)

        # When
        failed = status.failed

        # Then
        assert failed is (state in {UpdateState.DOWNLOAD_FAILED, UpdateState.VERIFY_FAILED,
                                    UpdateState.INSTALL_FAILED})


class TestUpdateStatusFooterVisible:
    @pytest.mark.parametrize('state', [
        UpdateState.DOWNLOAD_FAILED, UpdateState.VERIFY_FAILED, UpdateState.INSTALL_FAILED, UpdateState.AVAILABLE,
    ])
    @pytest.mark.parametrize(('failures', 'visible'), [(0, True), (1, True), (2, False), (3, False), (10, False)])
    def test_failures_and_available_stop_at_the_second_failure(
        self, state: UpdateState, failures: int, visible: bool
    ) -> None:
        """A 1ª falha aparece no rodapé; da 2ª em diante ele não insiste."""
        # Given
        status = UpdateStatusModel(state, _RELEASE, failures=failures)

        # When
        shown = status.footer_visible

        # Then
        assert shown is visible

    @pytest.mark.parametrize('state', [UpdateState.DOWNLOADING, UpdateState.READY])
    @pytest.mark.parametrize('failures', [0, 2, 9])
    def test_downloading_and_ready_always_show(self, state: UpdateState, failures: int) -> None:
        """Baixando ou pronto aparece mesmo depois de falhas anteriores."""
        # Given
        status = UpdateStatusModel(state, _RELEASE, failures=failures)

        # When
        shown = status.footer_visible

        # Then
        assert shown is True

    @pytest.mark.parametrize('state', [UpdateState.IDLE, UpdateState.CHECKING, UpdateState.UP_TO_DATE,
                                       UpdateState.INSTALLING])
    def test_other_states_never_show(self, state: UpdateState) -> None:
        """Ocioso, verificando, em dia ou instalando não ocupam o rodapé."""
        # Given
        status = UpdateStatusModel(state, _RELEASE)

        # When
        shown = status.footer_visible

        # Then
        assert shown is False
