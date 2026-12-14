from regression_api import scenario
from screens import DATES, cards, open_products, open_tab, order_groups, query, set_period


@scenario(start='products-empty')
def test_includes_first_and_last_day_of_the_period(ctx):
    start, end = ctx.value('date_start'), ctx.value('date_end')
    ctx.step(open_products, DATES)  # Dado: the fake sheet has orders on 07/12, 08/12 and 15/12/2026
    ctx.step(lambda a: (set_period(a, start, end), query(a))[0])
    ctx.step(cards)

    def first_day_left_out(app):
        open_tab(app, 'Por Pedido', 'products.order.')
        orders = set(order_groups(app))
        return {'order_0712_out': orders == {'90002,0', '90003,0', '90004,0'} and '90001,0' not in orders}

    ctx.step(first_day_left_out)
