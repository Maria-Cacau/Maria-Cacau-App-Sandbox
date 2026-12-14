"""Prova da trava de cobertura: funções novas para o PR de teste."""


def classify_total(total: float) -> str:
    """Classifica um total em faixas."""
    if total < 0:
        raise ValueError("total negativo")
    if total == 0:
        return "vazio"
    if total < 100:
        return "baixo"
    if total < 1000:
        return "medio"
    return "alto"
