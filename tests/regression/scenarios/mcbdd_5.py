from regression_api import scenario
from screens import DATES, open_products, query, set_period, table_rows

ORDER_DAY = '21/12/2026'  # the delivery date of the fake order 90005,0 (Pirulito 20, Trufa 10, "5 Trufa // 3 Pirulito")


@scenario(start='products-empty')
def test_adds_the_extra_items_of_outro_espec(ctx):
    ctx.step(open_products, DATES)
    ctx.step(lambda a: (set_period(a, ORDER_DAY, ORDER_DAY), query(a))[0])
    ctx.step(lambda a: {'pirulito_23_trufa_15': table_rows(a) == {'Pirulito': 23, 'Trufa': 15}, 'table_rows': table_rows(a)})
