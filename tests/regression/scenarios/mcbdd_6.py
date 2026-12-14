from regression_api import scenario
from screens import DATES, open_products, query, set_period, table_rows

FIRST_DAY, LAST_DAY = '28/12/2026', '29/12/2026'  # the fake orders 90006,0 (5 Brownie) and 90007,0 (3 brownie)


@scenario(start='products-empty')
def test_sums_the_same_product_with_different_capitals(ctx):
    ctx.step(open_products, DATES)
    ctx.step(lambda a: (set_period(a, FIRST_DAY, LAST_DAY), query(a))[0])

    def one_row_with_8(app):
        rows = table_rows(app)
        return {'one_row_of_8': len(rows) == 1 and next(iter(rows.values())) == 8 and next(iter(rows)).lower() == 'brownie', 'table_rows': rows}

    ctx.step(one_row_with_8)
