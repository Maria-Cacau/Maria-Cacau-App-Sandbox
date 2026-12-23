"""O conteúdo de cada planilha de teste e o que cada pedido testa.

Os pedidos são os do modo de teste (`maria_cacau_backend/testing/data`), mais os que só fazem sentido numa planilha
que guarda o que o app grava. As datas de pagamento da Meta contam a partir de hoje."""

from maria_cacau_backend.data_source.sheet_mapper import SheetCols
from maria_cacau_backend.testing.data import HEADER, rows
from maria_cacau_backend.testing.data._meta_orders import _meta_order
from maria_cacau_backend.testing.data._orders import _Item, _Order, _row

MAIN = "Planilha de teste"
OTHER = "Outra planilha"

PURPOSE: dict[str, str] = {
    "90001,0": "Primeiro dia do período; dia sem pendência (MCBDD-2, 3, 4, 11, 12, 22, 25, 30)",
    "90002,0": "Soma o mesmo produto; falta R$ 50,00 (MCBDD-2, 3, 11, 12, 14, 15, 22, 25, 27, 28, 39)",
    "90003,0": "Segundo tipo de entrega no dia (MCBDD-2, 3, 25, 28)",
    "90004,0": "Fora do dia consultado; último dia do período (MCBDD-4, 25)",
    "90005,0": "Itens de Outro Espec. somados (MCBDD-5)",
    "90006,0": "Mesmo produto, com maiúscula (MCBDD-6)",
    "90007,0": "Mesmo produto, com minúscula (MCBDD-6)",
    "90008,0": "Nome parecido não soma (MCBDD-7)",
    "90009,0": "Nome parecido não soma (MCBDD-7)",
    "90010,0": "Pago certo (MCBDD-24, 26, 29)",
    "90011,0": "Pagou R$ 20,00 a mais (MCBDD-24, 26, 29)",
    "90012,0": "Falta R$ 80,00 (MCBDD-24, 26, 29)",
    "90013,0": "Falta R$ 0,01 (MCBDD-24, 26, 29)",
    "90014,0": "Pago certo (MCBDD-24, 26, 29)",
    "91001,0": "Pago hoje e completo: pode enviar (MCBDD-62, 76)",
    "91002,0": "Já enviado (MCBDD-63)",
    "91003,0": "7º dia depois do pagamento: ainda vale (MCBDD-64, 76)",
    "91004,0": "8º dia: fora do prazo (MCBDD-64)",
    "91005,0": "Sem data do 1º pagamento (MCBDD-65)",
    "91006,0": "Sem telefone e sem e-mail (MCBDD-66)",
    "91007,0": "Só telefone e primeiro nome: dados incompletos (MCBDD-66, 83)",
    "91008,0": "Só e-mail (MCBDD-66)",
    "91009,0": "Valor zerado: o envio é recusado (MCBDD-74)",
    "91010,0": "Marcado Ignorado: não envia",
    "91011,0": "Reservado para o duplo clique em Enviar (MCBDD-67)",
    "91012,0": "Reservado para a Meta que recusa (MCBDD-70)",
    "91013,0": "Reservado para a Meta fora do ar (MCBDD-68)",
    "91014,0": "Reservado para enviar e buscar de novo",
    "95001,0": "Mesmo dia da outra, com resultado diferente: prova qual planilha está em uso (MCBDD-43, 44, 48, 50)",
}


def _extra() -> tuple[_Order, ...]:
    return (
        _meta_order("91010,0", {SheetCols.META_STATUS: "Ignorado"}),
        *(
            _meta_order(number)
            for number in ("91011,0", "91012,0", "91013,0", "91014,0")
        ),
    )


_OTHER = (
    _Order("95001,0", 3, "08/12/2026", "Sedex", (_Item("Bombom", 7, 3.00),), 0.0, 21.0),
)


def grid(sheet: str) -> list[list[str]]:
    """Cabeçalho e linhas da planilha no estado inicial de hoje."""
    contents = {
        MAIN: [*rows(), *(_row(order) for order in _extra())],
        OTHER: [_row(order) for order in _OTHER],
    }
    return [list(HEADER), *(list(row) for row in contents[sheet])]


def table(sheet: str) -> str:
    """O que cada pedido da planilha testa, em Markdown."""
    number, date = HEADER.index(SheetCols.ORDER), HEADER.index(SheetCols.DELIVERY_DATE)
    lines = [
        f"## {sheet}",
        "",
        "| Pedido | Entrega | O que testa |",
        "| --- | --- | --- |",
    ]
    return "\n".join(
        [
            *lines,
            *(
                f"| {row[number]} | {row[date]} | {PURPOSE[row[number]]} |"
                for row in grid(sheet)[1:]
            ),
        ]
    )
