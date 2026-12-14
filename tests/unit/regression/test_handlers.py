"""Os trechos das frases de `tests/regression/steps` que decidem se um texto errado passa, rodados com texto inventado e uma tela falsa.

Cenário:
- Enviar "fica desativado" reprova quando o botão sumiu, e "some" reprova quando ele só está desativado;
- um texto copiado só passa com as linhas do relatório inteiras: nem um número maior que termina igual, nem produto ou pendência a mais;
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


def products_report(period=("07/12/2026", "13/12/2026"), edit=lambda lines: lines):
    from steps import world

    start, end = period
    lines = [f"  {units} -> {name}" for name, units in world.products(start, end).items()]
    head = f"Entre {start} e {end} há {len(world.between(start, end))} pedido(s)"
    return "\n".join([head, *edit(lines)]) + "\n\n\n-------------------------------------------------------\n\n\n>> Dia 07/12/2026 - 1 pedido(s)\n  20 -> Pirulito\n"


@pytest.mark.parametrize(("edit", "passes"), [
    (lambda lines: lines, True),
    (lambda lines: lines[::-1], True),
    (lambda lines: [("1" + line.lstrip()) if "Pirulito" in line else line for line in lines], False),  # 125 -> Pirulito
    (lambda lines: [*lines, "  5 -> Brigadeiro"], False),
    (lambda lines: lines[1:], False),
])
def test_the_copied_report_of_produtos_passes_only_with_its_summary_lines_whole(dictionary, edit, passes):
    ctx = Ctx()
    ctx.mem.update(period=("07/12/2026", "13/12/2026"), copied=products_report(edit=edit))

    assert run(dictionary, "então", "o texto copiado traz o período, os totais e os produtos", ctx) is passes


def deliveries_report(edit=lambda text: text):
    from steps import world

    day = "08/12/2026"
    rows = world.between(day, day)
    kinds = {}
    for row in rows:
        kinds[row["modalidade"]] = kinds.get(row["modalidade"], 0) + 1
    pending = [f'{r["pedido"]} -> {r["nome comprador"]} | {r["modalidade"]} | {r["tel"]} | $: {world.to_pay(r)}' for r in rows if world.to_pay(r) > 0]
    text = f"Para o dia 08/12/26 temos: {len(rows)} pedido(s)\n" + "\n".join(f"{k} = {n}" for k, n in kinds.items()) + "\n\nFalta(m) pagar:\n" + "\n".join(pending)
    return edit(text)


@pytest.mark.parametrize(("edit", "passes"), [
    (lambda text: text, True),
    (lambda text: text.replace("Motoboy = 1", "Motoboy = 17"), False),
    (lambda text: text.replace("11 90000-0002", "11 90000-0099"), False),
    (lambda text: text.replace("$: 50.0", "$: 55.0"), False),
    (lambda text: text + "\n90009,0 -> Outra Pessoa | Sedex | 11 90000-0009 | $: 10.0", False),
])
def test_the_copied_report_of_entregas_passes_only_with_its_lines_whole(dictionary, edit, passes):
    ctx = Ctx()
    ctx.mem.update(day="08/12/2026", copied=deliveries_report(edit))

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
    ("Planilha selecionada", True),
    ("Planilha selecionada: Planilha de teste", True),
    ("Credenciais: configuradas", True),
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
