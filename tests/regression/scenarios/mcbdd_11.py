from regression_api import scenario
from screens import day_groups, open_products, open_tab, query, set_period


@scenario(start='products-empty')
def test_por_dia_groups_by_delivery_date(ctx):
    start, end = ctx.value('date_start'), ctx.value('date_end')
    ctx.step(lambda a: (open_products(a), set_period(a, start, end), query(a))[1])
    ctx.step(lambda a: open_tab(a, 'Por Dia', 'products.day.'))
    days = {}
    ctx.step(lambda a: days.update(day_groups(a)) or {'orders': days['07/12/2026'][0], 'items': days['07/12/2026'][1], 'day_0712': days['07/12/2026'] == (1, 30)})
    ctx.step(lambda a: {'day_0812': days['08/12/2026'] == (2, 50), 'days': days})
