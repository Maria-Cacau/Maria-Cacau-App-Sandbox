"""Origem dos dados do app no driver.

Cenários:
- o ambiente escolhe os dados fictícios do ambiente de teste;
- um ambiente de processo com outra origem é apontado como violação, e o correto não tem nenhuma;
- as credenciais da Meta fictícias são semeadas na pasta de dados do app.
"""

from tools.driver import data_mode


class TestDataMode:
    def test_environment_selects_fictional_data(self):
        # When / Then
        assert data_mode.environment() == {"MC_ENVIRONMENT": "test"}

    def test_wrong_origin_is_a_violation(self):
        # When / Then
        assert data_mode.violations({"MC_ENVIRONMENT": "test"}) == []
        assert data_mode.violations({"MC_ENVIRONMENT": "prod"}) == ["MC_ENVIRONMENT deve ser 'test'"]
        assert data_mode.violations({}) == ["MC_ENVIRONMENT deve ser 'test'"]

    def test_prepare_data_seeds_meta_credentials(self):
        # Given
        from maria_cacau.core.storage import SecurityStorage, StorageKey

        # When
        data_mode.prepare_data()

        # Then
        assert SecurityStorage().retrieve(StorageKey.META_ACCESS_TOKEN)
