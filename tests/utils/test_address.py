"""`normalize_zip`, `split_city_state` e `state_from_zip`: endereço brasileiro.

Cenários:
- CEP: só dígitos;
- cidade/UF: cidade sem acento, espaço e maiúscula; UF por sigla ou por extenso; UF inválida ou
  ausente vira `None`;
- UF pelo CEP: as duas pontas de cada faixa, as faixas do DF cortadas por Goiás, CEP curto ou com
  letra sem UF, só os 5 primeiros dígitos contam.
"""

import pytest

from maria_cacau_backend.utils import normalize_zip, split_city_state, state_from_zip


class TestNormalizeZip:
    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("01310-100", "01310100"),
            ("01.310-100", "01310100"),
            (" 01310100 ", "01310100"),
            ("", ""),
            ("sem cep", ""),
        ],
    )
    def test_keeps_only_digits(self, raw: str, expected: str) -> None:
        """O CEP digitado com ponto, hífen ou espaço vira só números."""
        # Given / When
        zip_code = normalize_zip(raw)

        # Then
        assert zip_code == expected


class TestSplitCityState:
    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("Rio de Janeiro - RJ", ("riodejaneiro", "rj")),
            ("Rio de Janeiro-rj", ("riodejaneiro", "rj")),
            ("São Paulo", ("saopaulo", None)),
            ("Manhuaçu - Minas Gerais", ("manhuacu", "mg")),
            ("Cuiabá - Mato Grosso", ("cuiaba", "mt")),
            ("Campo Grande - Mato Grosso do Sul", ("campogrande", "ms")),
            ("Belém - Pará", ("belem", "pa")),
            ("", ("", None)),
        ],
    )
    def test_city_without_accent_and_state_by_acronym_or_name(
        self, raw: str, expected: tuple[str, str | None]
    ) -> None:
        """O hash da cidade sai sem a UF; a UF vem como sigla de duas letras."""
        # Given / When
        parsed = split_city_state(raw)

        # Then
        assert parsed == expected

    @pytest.mark.parametrize(
        "raw", ["Cidade - R", "Cidade - 12", "Cidade - Atlantida", "Cidade - "]
    )
    def test_invalid_state_is_none(self, raw: str) -> None:
        """UF que não é sigla de duas letras nem nome de estado é descartada."""
        # Given / When
        _, state = split_city_state(raw)

        # Then
        assert state is None

    def test_only_the_first_hyphen_separates(self) -> None:
        """Hífen no nome do estado não vira UF."""
        # Given / When
        parsed = split_city_state("Cidade - Rio - RJ")

        # Then
        assert parsed == ("cidade", None)


class TestStateFromZip:
    @pytest.mark.parametrize(
        ("zip_code", "expected"),
        [
            ("00000", "sp"),
            ("19999", "sp"),
            ("20000", "rj"),
            ("28999", "rj"),
            ("29000", "es"),
            ("29999", "es"),
            ("30000", "mg"),
            ("39999", "mg"),
            ("40000", "ba"),
            ("48999", "ba"),
            ("49000", "se"),
            ("49999", "se"),
            ("50000", "pe"),
            ("56999", "pe"),
            ("57000", "al"),
            ("57999", "al"),
            ("58000", "pb"),
            ("58999", "pb"),
            ("59000", "rn"),
            ("59999", "rn"),
            ("60000", "ce"),
            ("63999", "ce"),
            ("64000", "pi"),
            ("64999", "pi"),
            ("65000", "ma"),
            ("65999", "ma"),
            ("66000", "pa"),
            ("68899", "pa"),
            ("68900", "ap"),
            ("68999", "ap"),
            ("69000", "am"),
            ("69299", "am"),
            ("69300", "rr"),
            ("69399", "rr"),
            ("69400", "am"),
            ("69899", "am"),
            ("69900", "ac"),
            ("69999", "ac"),
            ("70000", "df"),
            ("72799", "df"),
            ("72800", "go"),
            ("72999", "go"),
            ("73000", "df"),
            ("73699", "df"),
            ("73700", "go"),
            ("76799", "go"),
            ("76800", "ro"),
            ("76999", "ro"),
            ("77000", "to"),
            ("77999", "to"),
            ("78000", "mt"),
            ("78999", "mt"),
            ("79000", "ms"),
            ("79999", "ms"),
            ("80000", "pr"),
            ("87999", "pr"),
            ("88000", "sc"),
            ("89999", "sc"),
            ("90000", "rs"),
            ("99999", "rs"),
        ],
    )
    def test_range_boundaries(self, zip_code: str, expected: str) -> None:
        """As duas pontas de cada faixa de CEP caem no estado certo."""
        # Given / When
        state = state_from_zip(zip_code)

        # Then
        assert state == expected

    @pytest.mark.parametrize(
        ("zip_code", "expected"),
        [
            ("01310100", "sp"),
            ("72800999", "go"),
            ("70000000", "df"),
        ],
    )
    def test_only_the_first_five_digits_decide(
        self, zip_code: str, expected: str
    ) -> None:
        """O CEP completo de 8 dígitos é lido pelo prefixo."""
        # Given / When
        state = state_from_zip(zip_code)

        # Then
        assert state == expected

    @pytest.mark.parametrize("zip_code", ["", "0131", "abcde", "0131a100", "01 310"])
    def test_short_or_non_numeric_zip_has_no_state(self, zip_code: str) -> None:
        """CEP curto ou com letra não adivinha estado."""
        # Given / When
        state = state_from_zip(zip_code)

        # Then
        assert state is None
