"""Sandbox probe only, never in the app repository: scenarios made at run time from the live Notion ones with a small text replaced, to see
that the engine fails them. Nothing of the Notion text is stored here, only the words that change. Only these scenarios run."""

import notion

MUTANTS = [
    # (new id, scenario it comes from, text replaced, replacement)
    ('PROBE-1', 'MCBDD-62', 'o botão Enviar some', 'o botão Enviar fica desativado'),
    ('PROBE-2', 'MCBDD-74', 'Valor total zerado — pedido provavelmente cancelado" e nada', 'V" e nada'),
    ('PROBE-3', 'MCBDD-76', '"Erro DS06"', '"Erro"'),
    ('PROBE-4', 'MCBDD-4', 'o pedido de 07/12 fica de fora', 'o pedido de 20/12 fica de fora'),
    ('PROBE-5', 'MCBDD-44', 'a barra de status mostra "Planilha de teste"', 'a barra de status mostra "Planilha"'),
]


def apply(data: dict) -> list[str]:
    """Adds the mutants to `data` and returns their ids: the only scenarios of the run."""
    by_id = {s['id']: s for s in data['scenarios']}
    added = []
    for new_id, source, old, new in MUTANTS:
        if source not in by_id:  # the engine's own tests read scenarios that are not the live ones
            continue
        assert old in by_id[source]['text'], f'{source} has no {old!r}'
        added.append(new_id)
        text = notion.normalize(by_id[source]['text'].replace(old, new))
        data['scenarios'].append({'id': new_id, 'title': f'PROBE from {source}', 'text': text, 'text_hash': notion.text_hash(text), 'last_edited': 'local'})
    return added
