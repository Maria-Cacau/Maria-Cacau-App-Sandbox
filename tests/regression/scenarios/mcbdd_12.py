from regression_api import scenario
from screens import open_products, open_tab, order_groups, query, set_period

# The fake orders of the week: number -> (delivery type, customer phone)
WEEK = {'90001,0': ('Retirada', '11 90000-0001'), '90002,0': ('Motoboy', '11 90000-0002'), '90003,0': ('Correio', '11 90000-0003')}


@scenario(start='products-empty')
def test_por_pedido_lists_each_order_with_its_products(ctx):
    start, end = ctx.value('date_start'), ctx.value('date_end')
    ctx.step(lambda a: (open_products(a), set_period(a, start, end), query(a))[1])
    ctx.step(lambda a: open_tab(a, 'Por Pedido', 'products.order.'))

    def orders_with_delivery_and_phone(app):
        groups = order_groups(app)
        shown = {number: (g['delivery'], g['phone']) for number, g in groups.items()}
        return {'orders_with_delivery_and_phone': shown == WEEK, 'orders': shown}

    ctx.step(orders_with_delivery_and_phone)
