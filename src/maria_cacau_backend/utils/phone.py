"""Utilitários de telefone brasileiro."""

_LENGTHS_WITH_COUNTRY_CODE = (12, 13)


def normalize_phone(raw: str) -> str:
    """Só dígitos, com código do país.

    Nunca acrescenta o nono dígito: DDD acima de 28 não tem, e "corrigir" inventa um número que
    não existe. A regra é preservar o número como está registrado, só removendo formatação.
    O DDD 55 (Santa Maria, RS) se confunde com o código do país, então o tamanho decide: número
    brasileiro tem 10 ou 11 dígitos sem o código do país e 12 ou 13 com ele.
    Sem número algum, ou só com o código do país ("55"), devolve vazio.
    """
    digits = "".join(c for c in raw if c.isdigit())
    if digits in ("", "55"):
        return ""
    has_country_code = (
        digits.startswith("55") and len(digits) in _LENGTHS_WITH_COUNTRY_CODE
    )
    return digits if has_country_code else "55" + digits
