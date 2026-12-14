"""One test per essential scenario, driving the installed app. Each `ctx.step` is one line of the scenario text.

A step returns what it read through UI Automation, keyed like the scenario's expected values
(date_start, orders, product:<name>, ...). Validation compares those reads with the scenario text."""

import re

DATES = ('products.date_start', 'products.date_end')


def status(app) -> str:
    return app.text_of('status_bar.text')


def open_products(app) -> None:
    app.find('sidebar.item.products').click_input()
    if not app.screen_ids('products'):
        raise RuntimeError('the Produtos screen did not show its controls')


def set_period(app, start: str, end: str) -> dict:
    app.set_date('products.date_start.field', start)
    app.set_date('products.date_end.field', end)
    return {'date_start': app.read_date('products.date_start.field'), 'date_end': app.read_date('products.date_end.field')}


def query(app) -> None:
    app.find('products.query').click_input()
    if not app.until(lambda: 'products.empty_state' not in app.ids(), 30):
        raise RuntimeError('the empty state did not go away after Consultar')
    app.until(lambda: app.text_of('products.stat_orders.value').isdigit(), 10)


def cards(app) -> dict:
    return {'orders': int(app.text_of('products.stat_orders.value')), 'items': int(app.text_of('products.stat_items.value')),
            'products': int(app.text_of('products.stat_unique.value'))}


def table_rows(app) -> dict[str, int]:
    """Product name -> units, from the cells of the summary table (cells come as name, total, name, total, ...)."""
    cells = [e.window_text() for e in app.find('products.table.table').descendants(control_type='DataItem')]
    return {name: int(re.match(r'\d+', total).group(0)) for name, total in zip(cells[0::2], cells[1::2])}


def total_geral(app) -> dict:
    """The footer row "Total geral" is painted without a UI Automation text, so the total is the sum of the rows read,
    required to equal the "itens a expedir" card; the footer pixels are covered by the reference image."""
    total = sum(table_rows(app).values())
    if total != cards(app)['items']:
        raise RuntimeError(f'rows add up to {total} but the items card says {cards(app)["items"]}')
    return {'total': total}


def test_opens_authenticated_on_empty_products(ctx):
    ctx.step(lambda a: None, DATES)  # Dado: the fake credential and sheet come with MC_ENVIRONMENT=test
    ctx.step(lambda a: {}, DATES)  # Quando abro o app: the window is open and loaded
    ctx.step(lambda a: {'authenticated': status(a).startswith('Credenciais: configuradas'), 'sheet_active': 'Planilha selecionada:' in status(a)}, DATES)
    ctx.step(lambda a: {'empty_state': 'products.empty_state' in a.ids()}, DATES)


def test_query_by_click_updates_cards(ctx):
    start, end = ctx.value('date_start'), ctx.value('date_end')
    ctx.step(lambda a: (open_products(a), set_period(a, start, end))[1])
    ctx.step(query)
    ctx.step(cards)


def test_sums_same_product_across_orders(ctx):
    start, end = ctx.value('date_start'), ctx.value('date_end')
    ctx.step(lambda a: open_products(a))
    ctx.step(lambda a: (set_period(a, start, end), query(a))[0])
    ctx.step(lambda a: {f'product:{name}': units for name, units in table_rows(a).items()})
    ctx.step(total_geral)
