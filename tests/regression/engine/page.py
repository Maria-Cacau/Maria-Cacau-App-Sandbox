"""The list of phrases the tests understand, written from the dictionary: nothing in it is typed by hand."""

import re

TITLES = {'dado': 'Dado (o ponto de partida)', 'quando': 'Quando (o que a pessoa faz)', 'então': 'Então (o que a tela mostra)'}
WORDS = {'dado': 'Dado', 'quando': 'Quando', 'então': 'Então'}


def shape(template: str) -> str:
    """The template as a person reads it: {a:data} is <data>, [optional] is (opcional)."""
    return re.sub(r'\{(\w+):(\w+)\}', lambda m: f'<{m.group(2)}>', template).replace('[', '(').replace(']', ')').replace('|', '\\|')


def render(dictionary) -> str:
    rows = ['# Frases que o teste entende', '',
            'Gerada do dicionário do app (`tests/regression/steps`), nunca à mão: um teste confere que está em dia. '
            'Um cenário do Notion só roda se cada linha for uma destas frases ou várias ligadas por " e " ou " e depois ".', '']
    for kind, title in TITLES.items():
        rows += [f'## {title}', '', '| Frase | Exemplo | O que faz no app | Também aceita |', '|---|---|---|---|']
        for p in sorted((p for p in dictionary.patterns if p.kind == kind), key=lambda p: p.id):
            others = '<br>'.join(f'{WORDS[kind]} {shape(a)}' for a in p.aliases)
            rows.append(f'| {WORDS[kind]} {shape(p.template)} | {WORDS[kind]} {p.sample.replace("|", "\\|")} | {p.does} | {others} |')
        rows.append('')
    rows += ['## Tipos de valor', '', '| Tipo | Aceita (regex) |', '|---|---|']
    rows += [f'| <{name}> | `{kind.regex.replace("|", "\\|")}` |' for name, kind in sorted(dictionary.types.items())]
    return '\n'.join(rows) + '\n'
