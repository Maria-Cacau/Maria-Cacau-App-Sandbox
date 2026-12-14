from regression_api import scenario
from screens import copied, open_products, query, set_period


@scenario(start='products-empty')
def test_copy_puts_the_report_on_the_clipboard(ctx):
    start, end = ctx.value('date_start'), ctx.value('date_end')
    ctx.step(lambda a: (open_products(a), set_period(a, start, end), query(a))[1])
    text = {}
    ctx.step(lambda a: text.update(report=copied(a, 'products.copy')))

    def period_totals_and_products(app):
        report = text['report']
        has = [f'Entre {ctx.value("date_start")} e {ctx.value("date_end")} há 3 pedido(s)', '30 -> Bombom', '25 -> Pirulito', '25 -> Trufa']
        return {'copied_report': all(line in report for line in has), 'clipboard': report}

    ctx.step(period_totals_and_products)
