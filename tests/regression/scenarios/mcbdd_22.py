from regression_api import scenario
from screens import cards, day_groups, open_products, open_tab, order_groups, query, set_period, total_geral


@scenario(start='products-empty')
def test_cards_table_and_tabs_show_the_same_total(ctx):
    start, end = ctx.value('date_start'), ctx.value('date_end')
    ctx.step(lambda a: (open_products(a), set_period(a, start, end), query(a))[1])
    seen = {}

    def open_both_tabs(app):
        seen['summary'] = {'cards': cards(app), 'table': total_geral(app)['total']}
        open_tab(app, 'Por Dia', 'products.day.')
        seen['days'] = day_groups(app)
        open_tab(app, 'Por Pedido', 'products.order.')
        seen['orders'] = order_groups(app)

    ctx.step(open_both_tabs)

    def items_agree(app):
        by_day = sum(items for _, items in seen['days'].values())
        by_order = sum(sum(g['units'].values()) for g in seen['orders'].values())
        return {'items_total_everywhere': {seen['summary']['cards']['items'], seen['summary']['table'], by_day, by_order} == {80}}

    def orders_agree(app):
        by_day = sum(orders for orders, _ in seen['days'].values())
        return {'orders_total_everywhere': {seen['summary']['cards']['orders'], by_day, len(seen['orders'])} == {3}}

    ctx.step(items_agree)
    ctx.step(orders_agree)
