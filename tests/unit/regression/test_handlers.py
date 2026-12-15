"""Os trechos das frases de `tests/regression/steps` que decidem se um texto errado passa, rodados com texto inventado e uma tela falsa.

Cenário:
- Enviar "fica desativado" reprova quando o botão sumiu, e "some" reprova quando ele só está desativado;
- um texto copiado só passa com o relatório inteiro, todas as seções: nem um número maior que termina igual, nem produto, pedido ou pendência a mais, nem uma repetida;
- os itens de "Outro Espec." entram na conta, e "Sem nenhuma pendência!" não é um tipo de entrega;
- um texto do cenário encurtado (motivo, código do erro, barra de status) não passa por estar contido no que a tela mostra;
- "fica de fora" só vale para um dia que tem pedidos na planilha;
- o período de uma soma vem do cenário, não de uma semana fixa;
- abrir o formulário solta o foco do campo, e consultar Entregas abre Entregas.
"""

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

REGRESSION = Path(__file__).parents[2] / "regression"


@pytest.fixture(scope="module")
def dictionary():
    sys.path[:0] = [str(REGRESSION / "engine"), str(REGRESSION)]
    import layout
    return layout.dictionary(REGRESSION)


class Ctx:
    """O que uma frase vê do executor: guarda as comparações, a memória do cenário e as linhas dele."""

    def __init__(self, app=None, lines=()):
        self.app, self.lines, self.mem, self.checks = app, list(lines), {}, []

    def check(self, label, expected, read, ok=None):
        self.checks.append({"label": label, "ok": (expected == read) if ok is None else ok})

    def claim(self, key, name):
        pass

    def snap(self, key):
        pass

    @property
    def passed(self):
        return bool(self.checks) and all(c["ok"] for c in self.checks)


def run(dictionary, kind, text, ctx):
    [action] = dictionary.resolve(kind, text)
    action["pattern"].handler(ctx, **action["params"])
    return ctx.passed


@pytest.mark.parametrize(("seen", "text", "passes"), [
    ({"can": False, "hidden": True}, "a busca mostra o pedido com Enviar some", True),
    ({"can": False, "hidden": True}, "a busca mostra o pedido com Enviar fica desativado", False),
    ({"can": False, "hidden": False}, "a busca mostra o pedido com Enviar fica desativado", True),
    ({"can": False, "hidden": False}, "a busca mostra o pedido com Enviar some", False),
    ({"can": True, "hidden": False}, "a busca mostra o pedido com Enviar está ativo", True),
    ({"can": True, "hidden": False}, "a busca mostra o pedido com Enviar fica desativado", False),
])
def test_the_state_of_enviar_is_the_one_the_text_says_and_a_missing_button_is_not_a_disabled_one(dictionary, seen, text, passes):
    ctx = Ctx()
    ctx.mem.update(order="91001,0", seen={"91001,0": seen})

    assert run(dictionary, "então", text, ctx) is passes


DIVIDER = "\n\n" + "-" * 55


def products_report(period=("07/12/2026", "13/12/2026"), edit=lambda text: text):
    """The text the app copies in Produtos (summary use case), written from the fake sheet."""
    from steps import world

    start, end = period
    lines = lambda totals: "".join(f"{units:>4} -> {name}\n" for name, units in sorted(totals, key=lambda t: t[0].casefold()))
    orders = world.between(start, end)
    days = {}
    for order in orders:
        days.setdefault(order["data"], []).append(order)
    text = f"Entre {start} e {end} há {len(orders)} pedido(s)\n" + lines(world.totals(orders).items())
    per_day, per_order = "", ""
    for day, rows in days.items():
        header = f"\n\n\n>> Dia {day} - {len(rows)} pedido(s)"
        per_day += header + "\n" + lines(world.totals(rows).items())
        per_order += header
        for row in rows:
            per_order += f"\n\nPedido: {row['pedido']} | {row['modalidade']} | {row['tel']}\n" + lines((n, q) for n, q in world.order_products(row))
    return edit(text + DIVIDER + per_day + DIVIDER + per_order)


@pytest.mark.parametrize(("edit", "passes"), [
    (lambda text: text, True),
    (lambda text: text.replace("  30 -> Bombom", " 130 -> Bombom", 1), False),  # a bigger number that ends the same
    (lambda text: text.replace(DIVIDER, "   5 -> Brigadeiro\n" + DIVIDER, 1), False),
    (lambda text: text.replace("  25 -> Trufa\n", "", 1), False),  # a product line gone
    (lambda text: text.replace(">> Dia 08/12/2026 - 2 pedido(s)", ">> Dia 08/12/2026 - 3 pedido(s)", 1), False),  # a day total
    (lambda text: text.replace("   5 -> Pirulito", "   6 -> Pirulito", 1), False),  # a product of a day
    (lambda text: text[::-1].replace("afurT >- 51", "afurT >- 61", 1)[::-1], False),  # a product of the last order
    (lambda text: text.replace("11 90000-0002", "11 90000-0099"), False),  # the phone of an order
    (lambda text: text + "\n\nPedido: 90003,0 | Correio | 11 90000-0003\n  15 -> Trufa\n", False),  # an order twice
    (lambda text: text.split(DIVIDER)[0] + DIVIDER + text.split(DIVIDER)[1], False),  # a section gone
])
def test_the_copied_report_of_produtos_passes_only_with_its_three_sections_whole(dictionary, edit, passes):
    ctx = Ctx()
    ctx.mem.update(period=("07/12/2026", "13/12/2026"), copied=products_report(edit=edit))

    assert run(dictionary, "então", "o texto copiado traz o período, os totais e os produtos", ctx) is passes


def test_the_items_of_outro_espec_are_counted_as_the_app_counts_them():
    from steps import world

    row = {"prod1": "Bombom", "q1": "10", "prod2": "", "outro espec.": "5 bombom // 3 Pirulito // sem número // 2 Pirulito"}

    assert world.order_products(row) == [("Bombom", 15), ("Pirulito", 5)]
    assert world.products("21/12/2026", "21/12/2026") == {"Pirulito": 23, "Trufa": 15}


def deliveries_report(edit=lambda text: text, day="08/12/2026"):
    from steps import world

    rows = world.between(day, day)
    kinds = {}
    for row in rows:
        kinds[row["modalidade"]] = kinds.get(row["modalidade"], 0) + 1
    pending = [f'{r["pedido"]} -> {r["nome comprador"]} | {r["modalidade"]} | {r["tel"]} | $: {world.to_pay(r)}' for r in rows if world.to_pay(r) > 0]
    closing = "Falta(m) pagar:\n" + "\n".join(pending) if pending else "Sem nenhuma pendência!"
    text = f"Para o dia {day[:6]}{day[8:]} temos: {len(rows)} pedido(s)\n" + "\n".join(f"{k} = {n}" for k, n in kinds.items()) + "\n\n" + closing
    return edit(text)


@pytest.mark.parametrize(("edit", "passes"), [
    (lambda text: text, True),
    (lambda text: text.replace("Motoboy = 1", "Motoboy = 17"), False),
    (lambda text: text.replace("11 90000-0002", "11 90000-0099"), False),
    (lambda text: text.replace("$: 50.0", "$: 55.0"), False),
    (lambda text: text + "\n90009,0 -> Outra Pessoa | Sedex | 11 90000-0009 | $: 10.0", False),
    (lambda text: text + "\n" + text.splitlines()[-1], False),  # the same pending order twice
    (lambda text: text.replace("Falta(m) pagar:\n", "Falta(m) pagar:\n\n"), True),  # a blank line is not a line
    (lambda text: text.partition("\n\nFalta")[0], False),  # the pending part gone
])
def test_the_copied_report_of_entregas_passes_only_with_its_lines_whole(dictionary, edit, passes):
    ctx = Ctx()
    ctx.mem.update(day="08/12/2026", copied=deliveries_report(edit))

    assert run(dictionary, "então", "o texto traz o dia, a quantidade por tipo e a pendência com o telefone", ctx) is passes


@pytest.mark.parametrize(("edit", "passes"), [
    (lambda text: text, True),
    (lambda text: text.replace("Retirada = 1", "Retirada = 1\nSem nenhuma pendência!"), False),  # never a type of delivery
    (lambda text: text.replace("Sem nenhuma pendência!", "Falta(m) pagar:\n90001,0 -> Outra Pessoa | Retirada | 11 90000-0001 | $: 10.0"), False),
    (lambda text: text.replace("Sem nenhuma pendência!", ""), False),
])
def test_the_copied_report_of_a_day_with_nothing_pending_says_so_and_does_not_count_it_as_a_delivery_type(dictionary, edit, passes):
    ctx = Ctx()
    ctx.mem.update(day="07/12/2026", copied=deliveries_report(edit, day="07/12/2026"))

    assert run(dictionary, "então", "o texto traz o dia, a quantidade por tipo e a pendência com o telefone", ctx) is passes


@pytest.mark.parametrize(("reason", "passes"), [
    ("Valor total zerado — pedido provavelmente cancelado", True),
    ("Valor total zerado — pedido provavelmente cancelado.", True),
    ("Valor total zerado", False),
    ("V", False),
])
def test_the_reason_of_a_refused_send_is_compared_whole_apart_from_its_final_period(dictionary, monkeypatch, reason, passes):
    from steps import meta

    monkeypatch.setattr(meta, "meta_posts", list)
    ctx = Ctx()
    ctx.mem["envio"] = {"notice": "Não foi possível enviar", "note": "Valor total zerado — pedido provavelmente cancelado."}

    assert run(dictionary, "então", f'o envio mostra "{reason}" e nada vai para a Meta', ctx) is passes


@pytest.mark.parametrize(("code", "passes"), [("Erro DS06", True), ("Erro", False), ("DS06", False)])
def test_the_error_code_of_a_dialog_is_one_of_its_texts_whole(dictionary, monkeypatch, code, passes):
    from steps import meta

    monkeypatch.setattr(meta, "wait_dialog", lambda app, text, seconds=20: ["MC Consultas", "Erro DS06", "Sem conexão com a internet.", "OK"])
    monkeypatch.setattr(meta, "can_send", lambda app: False)
    ctx = Ctx(SimpleNamespace(ids=lambda: {"meta.empty_state"}))
    text = f'aparece o diálogo "{code}" e a tela volta a ficar vazia, sem poder enviar o pedido anterior'

    assert run(dictionary, "então", text, ctx) is passes


@pytest.mark.parametrize(("text", "passes"), [
    ("Planilha de teste", True),
    ("Planilha selecionada: Planilha de teste", True),
    ("Credenciais: configuradas", True),
    ("configuradas", True),
    ("Planilha selecionada", False),
    ("Credenciais", False),
    ("Planilha", False),
    ("Cred", False),
    ("teste", False),
])
def test_a_text_in_the_status_bar_is_a_segment_or_a_part_of_one_not_a_piece_of_a_word(dictionary, monkeypatch, text, passes):
    from steps import common

    monkeypatch.setattr(common, "status", lambda app: "Credenciais: configuradas     Planilha selecionada: Planilha de teste — planilha-de-teste")

    assert run(dictionary, "então", f'a barra de status mostra "{text}"', Ctx()) is passes


def test_the_bar_that_is_one_whole_text_matches_it(dictionary, monkeypatch):
    from steps import common

    monkeypatch.setattr(common, "status", lambda app: "Credenciais não configuradas")

    assert run(dictionary, "então", 'a barra mostra "Credenciais não configuradas"', Ctx()) is True
    assert run(dictionary, "então", 'a barra mostra "Credenciais não"', Ctx()) is False


@pytest.mark.parametrize(("day", "passes"), [("15/12", True), ("20/12", False)])
def test_a_day_is_left_out_only_when_the_sheet_has_orders_on_it(dictionary, monkeypatch, day, passes):
    from steps import products, world

    period = ("08/12/2026", "14/12/2026")
    monkeypatch.setattr(products, "open_tab", lambda *args: None)
    monkeypatch.setattr(products, "order_groups", lambda app: {o["pedido"]: {} for o in world.between(*period)})
    ctx = Ctx()
    ctx.mem["period"] = period

    assert run(dictionary, "então", f"o pedido de {day} fica de fora", ctx) is passes


def test_the_period_of_a_sum_is_the_one_the_scenario_consults(dictionary):
    from steps import world

    start, end = "11/01/2027", "17/01/2027"
    quantities = {}
    for row in world.between(start, end):
        for name, units in world.items(row):
            quantities.setdefault(name, []).append(units)
    name, units = next(iter(quantities.items()))
    text = f"Dado que pedidos diferentes do período têm {name} ({' e '.join(map(str, units))})\nQuando consulto de {start} a {end}"
    lines, problems = dictionary.read(text)
    assert problems == []

    assert run(dictionary, "dado", f"que pedidos diferentes do período têm {name} ({' e '.join(map(str, units))})", Ctx(lines=lines))
    assert not run(dictionary, "dado", f"que pedidos diferentes do período têm {name} ({' e '.join(map(str, [*units, 1]))})", Ctx(lines=lines))


def test_a_sum_without_a_period_in_the_scenario_is_refused(dictionary):
    lines, _ = dictionary.read("Dado que pedidos diferentes do período têm Pirulito (20 e 5)\nQuando clico em Consultar")

    with pytest.raises(AssertionError, match="define um"):
        run(dictionary, "dado", "que pedidos diferentes do período têm Pirulito (20 e 5)", Ctx(lines=lines))


def test_the_connect_form_gives_up_the_focus_so_the_caret_is_not_in_the_image(dictionary, monkeypatch):
    from steps import settings

    calls = []
    monkeypatch.setattr(settings, "open_settings", lambda app: calls.append("settings"))
    monkeypatch.setattr(settings, "open_form", lambda app: calls.append("form"))
    monkeypatch.setattr(settings, "rows", lambda app: [])
    monkeypatch.setattr(settings, "SIMULATION", SimpleNamespace(stored=dict))
    app = SimpleNamespace(blur=lambda: calls.append("blur"), ids=lambda: {"settings.link.field"})

    assert run(dictionary, "dado", "que abri o formulário de conectar", Ctx(app))
    assert calls == ["settings", "form", "blur"]


def test_consulting_entregas_opens_entregas_first(dictionary, monkeypatch):
    from steps import deliveries

    calls = []
    monkeypatch.setattr(deliveries, "open_deliveries", lambda app: calls.append("open"))
    monkeypatch.setattr(deliveries, "query_day", lambda app, day: calls.append("query") or day)

    assert run(dictionary, "quando", "consulto Entregas em 08/12/2026", Ctx(SimpleNamespace()))
    assert calls == ["open", "query"]


@pytest.mark.parametrize(("text", "items"), [
    ("Bombom 30 e Pão (P) 3", {"Bombom": 30, "Pão (P)": 3}),
    ("Bolo-Rei 25", {"Bolo-Rei": 25}),
    ("Bombom 30, Pão de Mel 4 e Trufa (G) 12", {"Bombom": 30, "Pão de Mel": 4, "Trufa (G)": 12}),
])
def test_the_names_of_a_list_of_items_keep_their_punctuation(dictionary, text, items):
    [action] = dictionary.resolve("então", f"a tabela mostra {text}")

    assert action["params"]["l"] == items


@pytest.mark.parametrize("text", ["Bombom 30 e Bombom 5", "Bombom 30, Pão (P) 3 e BOMBOM 2"])
def test_an_item_repeated_in_a_list_is_refused_instead_of_collapsed(dictionary, text):
    from phrases import PhraseError

    with pytest.raises(PhraseError, match="mais de uma vez"):
        dictionary.resolve("então", f"a tabela mostra {text}")


def test_text_left_over_in_a_list_of_items_is_refused(dictionary):
    from phrases import PhraseError
    from steps import values

    with pytest.raises(PhraseError, match="não é um item"):
        values.pairs("Bombom 30 e sobrou algo")


@pytest.mark.parametrize(("card", "passes"), [
    ("Status Configurado Conta loja@exemplo.iam Arquivo cert.json", True),
    ("Status Configurado Conta loja@exemplo.iam Arquivo cert json", True),  # OCR dropped the dot
    ("Status Configurado Conta loja@exemplo.iam Arquivo old-cert.json", False),  # a longer name is another file
    ("Status Configurado Conta loja@exemplo.iam Arquivo cert.jso", False),  # a shortened one, too
    ("Status Configurado Conta loja@exemplo.iam Arquivo", False),
    ("Status Configurado Conta cert.json", False),  # the name outside the file row is not the file
])
def test_the_file_name_of_the_certificate_card_is_compared_whole(dictionary, monkeypatch, card, passes):
    from steps import settings

    monkeypatch.setattr(settings, "open_settings", lambda app: None)
    monkeypatch.setattr(settings, "select_certificate", lambda app, path: None)
    monkeypatch.setattr(settings, "account_file", lambda name: name)
    monkeypatch.setattr(settings, "_card", lambda app: card)

    assert run(dictionary, "dado", 'que o certificado "cert.json" está configurado', Ctx()) is passes
