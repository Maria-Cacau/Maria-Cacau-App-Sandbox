"""O dicionário de frases da regressão de release (`tests/regression/steps`).

Cenário:
- uma linha casa inteira com uma frase, e o singular, o plural e as listas de qualquer tamanho valem onde a frase os aceita;
- um Dado que descreve dados confere a planilha falsa e reprova quando o texto mente;
- a lista de frases do repositório é a que o dicionário gera;
- cada exemplo casa só com a própria frase.
"""

import sys
from pathlib import Path

import pytest

REGRESSION = Path(__file__).parents[2] / "regression"


@pytest.fixture(scope="module")
def dictionary():
    sys.path[:0] = [str(REGRESSION / "engine"), str(REGRESSION)]
    import layout
    return layout.dictionary(REGRESSION)


class Ctx:
    """Quem roda um Dado que só lê a planilha falsa: guarda as comparações."""

    def __init__(self, lines):
        self.checks, self.mem, self.lines = [], {}, lines

    def check(self, label, expected, read, ok=None):
        self.checks.append({"label": label, "ok": (expected == read) if ok is None else ok})


def run_given(dictionary, text):
    """Roda o Dado (a primeira linha de `text`); as outras linhas são só o cenário em volta dele."""
    lines, problems = dictionary.read(text)
    assert problems == []
    ctx = Ctx(lines)
    for action in lines[0]["actions"]:
        action["pattern"].handler(ctx, **action["params"])
    return ctx.checks


def test_the_phrases_page_in_the_repository_is_the_one_the_dictionary_writes(dictionary):
    import page

    assert (REGRESSION / "PHRASES.md").read_text(encoding="utf-8") == page.render(dictionary)


def test_the_example_of_each_phrase_matches_that_phrase_and_no_other(dictionary):
    for pattern in dictionary.patterns:
        actions = dictionary.resolve(pattern.kind, pattern.sample)

        assert [a["pattern"].id for a in actions] == [pattern.id], pattern.id


@pytest.mark.parametrize("text", [
    "Dado que há pedidos em 07, 08 e 15/12/2026\nQuando consulto de 08/12/2026 a 15/12/2026\nEntão vejo 3 pedidos, 62 itens e 4 produtos e mais um",
    "Dado que há pedidos em 07, 08 e 15/12/2026\nQuando consulto de 08/12/2026 a 15/12/2026\nEntão o total de entregas é 25 e 80",
    "Dado que existe uma credencial salva\nQuando abro o app",
])
def test_a_line_is_matched_whole_so_extra_text_is_an_unknown_phrase(dictionary, text):
    assert dictionary.read(text)[1]


def test_an_unknown_phrase_names_the_scenario_line_and_the_three_closest(dictionary):
    import plan

    text = "Dado que estou em Produtos, com o período de 07/12/2026 a 13/12/2026\nQuando aperto Consultar\nEntão os cards mostram 3 pedidos, 80 itens e 3 produtos"
    report = plan.check([{"id": "T-1", "title": "t", "text": text}], dictionary, [])

    why = report["problems"][0]["why"][0]
    assert report["failing"] and why.startswith("linha 2: frase desconhecida (quando)") and why.count("\n  - ") == 3 and "clico em {b:botao}" in why


@pytest.mark.parametrize(("given", "wrong"), [
    ("Dado que em 11/01/2027 faltam R$ 80,00, R$ 0,01, R$ 0,00 e um pagou R$ 20,00 a mais", "Dado que em 11/01/2027 faltam R$ 81,00, R$ 0,01, R$ 0,00 e um pagou R$ 20,00 a mais"),
    ("Dado que 11/01/2027 tem 2 pedidos de Retirada, 1 de Motoboy e 2 de Sedex", "Dado que 11/01/2027 tem 3 pedidos de Retirada, 1 de Motoboy e 2 de Sedex"),
    ("Dado que o pedido 90002,0 tem R$ 50,00 a pagar", "Dado que o pedido 90002,0 tem R$ 51,00 a pagar"),
    ("Dado que em 08/12/2026 há 2 pedidos, 1 deles pendente", "Dado que em 08/12/2026 há 2 pedidos, 2 deles pendente"),
    ("Dado que pedidos diferentes do período têm Pirulito (20 e 5) e Trufa (10 e 15)\nQuando consulto de 07/12/2026 a 13/12/2026",
     "Dado que pedidos diferentes do período têm Pirulito (20 e 6) e Trufa (10 e 15)\nQuando consulto de 07/12/2026 a 13/12/2026"),
    ("Dado que um pedido tem 5 Brownie e outro tem 3 brownie", "Dado que um pedido tem 5 Brownie e outro tem 4 brownie"),
    ("Dado que há pedidos em 07, 08 e 15/12/2026", "Dado que há pedidos em 07, 09 e 15/12/2026"),
])
def test_a_given_that_states_data_is_checked_against_the_fake_sheet(dictionary, given, wrong):
    assert run_given(dictionary, given) and all(c["ok"] for c in run_given(dictionary, given))
    assert not all(c["ok"] for c in run_given(dictionary, wrong))


@pytest.mark.parametrize(("kind", "text", "values"), [
    ("então", "os cards mostram 1 pedido, 1 item e 1 produto", {"a": 1, "b": 1, "c": 1}),
    ("então", "vejo 2 pedidos, 1 item e 4 produtos", {"a": 2, "b": 1, "c": 4}),
    ("então", "07/12 mostra 1 pedido e 1 item", {"dia": "07/12", "a": 1, "b": 1}),
    ("então", "vejo 1 pendência: a de R$ 80,00", {"n": 1, "v": ["R$ 80,00"]}),
    ("então", "vejo 3 entregas, uma de Motoboy, uma de Correio e uma de Sedex", {"n": 3, "l": ["Motoboy", "Correio", "Sedex"]}),
    ("dado", "que em 11/01/2027 faltam R$ 80,00 e R$ 0,01", {"dia": "11/01/2027", "v": ["R$ 80,00", "R$ 0,01"], "e": None}),
    ("dado", "que em 11/01/2027 faltam R$ 1,00, R$ 2,00, R$ 3,00, R$ 4,00 e um pagou R$ 20,00 a mais", {"v": ["R$ 1,00", "R$ 2,00", "R$ 3,00", "R$ 4,00"], "e": "R$ 20,00"}),
    ("dado", "que em 08/12/2026 há 1 pedido, 1 deles pendente", {"dia": "08/12/2026", "n": 1, "m": 1}),
])
def test_singular_plural_and_lists_of_any_length_are_the_same_phrase_with_other_values(dictionary, kind, text, values):
    [action] = dictionary.resolve(kind, text)

    assert values.items() <= action["params"].items()


def test_the_fields_meta_receives_are_the_ones_the_order_has(dictionary):
    from steps import world

    assert world.meta_keys(world.order("91001,0")) == ["country", "ct", "em", "fn", "ln", "ph", "st", "zp"]
    assert world.meta_keys(world.order("91007,0")) == ["country", "fn", "ph"]


def test_reading_the_dictionary_needs_no_windows_module(dictionary):
    assert "pywinauto" not in sys.modules and "psutil" not in sys.modules
