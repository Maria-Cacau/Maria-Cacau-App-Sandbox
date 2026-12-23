"""Normaliza headers inconsistentes da planilha para os valores canônicos dos enums."""

from typing import ClassVar

from .sheet_mapper import COLUMN_ALIASES, PaymentCols, ProductCols


class SheetNormalizer:
    """Traduz headers reais da planilha para os nomes canônicos definidos nos enums.

    Aplicado sobre o list[dict] retornado pelo _SheetsViewModel antes de ser entregue
    ao repositório — isola o conhecimento sobre bugs da planilha num único lugar.
    """

    # header_real -> valor_canônico_do_enum
    _RENAMES: ClassVar[dict[str, str]] = {
        "valor pg 1": PaymentCols.AMOUNT.slot(1),  # espaço extra no slot 1
        "data 6ªpgto": PaymentCols.DATE.slot(
            3
        ),  # número trocado (deveria ser data 3ªpgto)
        **COLUMN_ALIASES,
    }

    @classmethod
    def normalize(cls, rows: list[dict]) -> list[dict]:
        if not rows:
            return rows
        rows = cls._rename_keys(rows)
        rows = cls._fix_prod4(rows)
        return rows

    @classmethod
    def _rename_keys(cls, rows: list[dict]) -> list[dict]:
        # Planilha com o título já corrigido: a coluna certa existe, e o nome torto é outra coluna.
        renames = {
            wrong: right
            for wrong, right in cls._RENAMES.items()
            if right not in rows[0]
        }
        return [{renames.get(k, k): v for k, v in row.items()} for row in rows]

    @classmethod
    def _fix_prod4(cls, rows: list[dict]) -> list[dict]:
        """Renomeia a coluna que segue prod3 para prod4, independente do header atual.

        Abordagem posicional: localiza prod3 no header e renomeia a coluna seguinte.
        Seguro mesmo que existam outras colunas com header '-' na planilha.
        """
        keys = list(rows[0].keys())
        try:
            # +4 pula $unit3, valor3, q4 — o header real de prod4 na planilha é '-'
            target_pos = keys.index(ProductCols.NAME.slot(3)) + 4
        except ValueError:
            return rows

        prod4_key = ProductCols.NAME.slot(4)
        if keys[target_pos] == prod4_key:
            return rows

        return [cls._rename_at(row, target_pos, prod4_key) for row in rows]

    @staticmethod
    def _rename_at(row: dict, pos: int, new_key: str) -> dict:
        items = list(row.items())
        items[pos] = (new_key, items[pos][1])
        return dict(items)
