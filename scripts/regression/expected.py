"""Parses the expected values out of a scenario's Given/When/Then text (Portuguese keywords).

Every value the scenario promises becomes an expectation with a key. Validation later demands that the
run read each key through UI Automation; a promise that nothing reads fails."""

import re

KEYWORDS = ('Dado', 'Quando', 'Então', 'E')
DATE = r'\d{2}/\d{2}/\d{4}'
COUNTS = {'pedido': 'orders', 'item': 'items', 'iten': 'items', 'produto': 'products'}  # by noun prefix, singular or plural
FLAGS = (('autenticada', 'authenticated'), ('planilha ativa', 'sheet_active'), ('estado vazio', 'empty_state'))


def lines(text: str) -> list[tuple[str, str, str]]:
    """(keyword, effective keyword, text without keyword): "E" inherits the previous keyword."""
    result, current = [], 'Dado'
    for raw in text.splitlines():
        word, _, rest = raw.strip().partition(' ')
        if word not in KEYWORDS:
            raise ValueError(f'line does not start with Dado/Quando/Então/E: {raw!r}')
        if word != 'E':
            current = word
        result.append((word, current, rest))
    return result


def line_expectations(effective: str, text: str) -> list[tuple[str, object]]:
    found: list[tuple[str, object]] = []
    period = re.search(rf'({DATE}) a ({DATE})', text)
    if period:
        found += [('date_start', period.group(1)), ('date_end', period.group(2))]
    if effective != 'Então':
        return found
    for number, noun in re.findall(r'(\d+) (pedidos?|itens|item|produtos?)', text):
        found.append((next(key for prefix, key in COUNTS.items() if noun.startswith(prefix)), int(number)))
    total = re.search(r'total geral é (\d+)', text)
    if total:
        found.append(('total', int(total.group(1))))
    table = re.search(r'tabela mostra (.+)$', text)
    if table:
        for part in re.split(r',| e ', table.group(1)):
            name, number = re.fullmatch(r'\s*(.+?)\s+(\d+)\s*', part).groups()
            found.append((f'product:{name}', int(number)))
    for phrase, key in FLAGS:
        if phrase in text:
            found.append((key, True))
    return found


def parse(text: str) -> dict:
    """{'lines': [...], 'expectations': [{key, value, line}], 'unparsed': [line index of Então lines with no value]}."""
    parsed = lines(text)
    expectations, unparsed, seen = [], [], set()
    for index, (keyword, effective, rest) in enumerate(parsed):
        values = line_expectations(effective, rest)
        for key, value in values:
            if key not in seen:
                seen.add(key)
                expectations.append({'key': key, 'value': value, 'line': index})
        if effective == 'Então' and not values:
            unparsed.append(index)
    return {'lines': [{'keyword': k, 'effective': e, 'text': t} for k, e, t in parsed],
            'expectations': expectations, 'unparsed': unparsed}
