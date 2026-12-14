"""The kinds of value a phrase can hold, and the words that mean one value."""

import re

from phrases import PhraseError

MONEY = r'R\$ \d[\d.]*,\d{2}'
ORDER = r'\d{5},\d'
NAME = r'[A-ZÀ-Ú][\wÀ-ú]*(?: [A-ZÀ-Ú][\wÀ-ú]*)*'


ITEM_NAME = r'[A-ZÀ-Ú]\S*(?: \S+)*?'
ITEM = rf'{ITEM_NAME} \d+'
NEXT_ITEM = re.compile(rf'({ITEM_NAME}) (\d+)(?=,| e |$)')  # the same item as ITEM, now with its two parts; ends at a separator or the end


def pairs(text: str) -> dict[str, int]:
    """'Bombom 30, Pirulito 25 e Trufa 25' -> {'Bombom': 30, 'Pirulito': 25, 'Trufa': 25}. A name repeated, or text left that
    is not an item, is refused: every word of the line must end up in the result."""
    found: dict[str, int] = {}
    position = 0
    while position < len(text):
        item = NEXT_ITEM.match(text, position)
        if not item:
            raise PhraseError(f'"{text[position:]}" não é um item (produto e quantidade) em "{text}"')
        name = item.group(1)
        if name.casefold() in {n.casefold() for n in found}:
            raise PhraseError(f'"{name}" aparece mais de uma vez em "{text}"')
        found[name] = int(item.group(2))
        position = item.end()
        if position < len(text):
            separator = re.match(r', | e ', text[position:])
            if not separator:
                raise PhraseError(f'depois de "{item.group(0)}" vem "{text[position:]}", que não é um item em "{text}"')
            position += separator.end()
    return found


def register(d) -> None:
    def counted(name: str, singular: str, plural: str) -> None:
        d.type(name, rf'\d+ (?:{plural}|{singular})', lambda text: int(text.split()[0]), f'3 {plural}')

    d.type('data', r'\d{2}/\d{2}/\d{4}', sample='07/12/2026')
    d.type('dia', r'\d{2}/\d{2}', sample='07/12')
    d.type('n', r'\d+', int, '3')
    d.type('pedido', ORDER, sample='91001,0')
    d.type('pedidos', rf'(?:o |os pedidos )?{ORDER}(?:(?:,| e) (?:o )?{ORDER})*', lambda t: re.findall(ORDER, t), '91001,0')
    d.type('valor', MONEY, sample='R$ 80,00')
    d.type('valores', rf'{MONEY}(?:(?:,| e) (?:a de )?{MONEY})*', lambda t: re.findall(MONEY, t), 'R$ 80,00')
    d.type('tel', r'\d{2} \d{5}-\d{4}', sample='11 90000-0001')
    d.type('txt', r'[^"]+', sample='texto')
    d.type('nome', NAME, sample='Motoboy')
    d.type('palavra', r'[\wÀ-ú]+', sample='Brownie')
    d.type('cod', r'DS\d{2}', sample='DS18')
    d.type('itens', rf'{ITEM}(?:(?:,| e) {ITEM})*', pairs, 'Bombom 30, Pirulito 25')
    counted('qpedidos', 'pedido', 'pedidos')
    counted('qitens', 'item', 'itens')
    counted('qprodutos', 'produto', 'produtos')
    counted('qpendencias', 'pendência', 'pendências')
    counted('qentregas', 'entrega', 'entregas')
    one_of = rf'uma de {NAME}'
    d.type('umade', rf'{one_of}(?:(?:,| e) {one_of})*', lambda t: re.findall(rf'uma de ({NAME})', t), 'uma de Motoboy e uma de Correio')
    amounts = r'[A-ZÀ-Ú]\S* \(\d+(?: e \d+)*\)'
    d.type('quantidades', rf'{amounts}(?:(?:,| e) {amounts})*',
           lambda t: {name: [int(n) for n in re.findall(r'\d+', numbers)] for name, numbers in re.findall(r'(\S+) \(([^)]*)\)', t)}, 'Pirulito (20 e 5)')
    d.type('tipos', r'\d+ (?:pedidos? )?de \w+(?:(?:,| e) \d+ de \w+)*', lambda t: {name: int(n) for n, name in re.findall(r'(\d+) (?:pedidos? )?de (\w+)', t)}, '2 pedidos de Retirada')
    d.type('dias', r'\d{2}(?:, \d{2})*(?: e \d{2})?/\d{2}/\d{4}',
           lambda t: [f'{day}/{t.split("/", 1)[1]}' for day in re.findall(r'\d{2}', t.split('/')[0])], '07, 08 e 15/12/2026')
    d.choice('aba', {'Por Dia': 'Por Dia', 'Por Pedido': 'Por Pedido'})
    d.choice('botao', {'Consultar': 'consultar', 'Copiar': 'copiar', 'Salvar': 'salvar', 'Enviar para a Meta': 'enviar', 'Enviar': 'enviar'})
    d.choice('estado', {'fica desativado': 'desativado', 'está desativado': 'desativado', 'desativado': 'desativado', 'está ativo': 'ativo', 'fica ativo': 'ativo',
                        'ativo': 'ativo', 'some': 'oculto', 'está oculto': 'oculto', 'oculto': 'oculto'})
    d.choice('detalhe', {'a data de hoje': 'hoje', 'a data do pagamento e o limite de 7 dias': 'prazo'})
    d.choice('meta', {'está fora do ar': 'down', 'vai recusá-lo': 'refuse'})
