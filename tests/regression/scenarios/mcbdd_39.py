from regression_api import scenario
from screens_deliveries import copy_report, open_deliveries, query_day

DAY = '08/12/2026'


@scenario(start='deliveries-empty')
def test_copy_puts_the_deliveries_report_on_the_clipboard(ctx):
    ctx.step(lambda a: (open_deliveries(a), {'day': query_day(a, DAY)})[1], ())
    report = {}
    ctx.step(lambda a: report.update(text=copy_report(a)))

    def day_types_and_pending_with_phone(app):
        text = report['text']
        has = ['Para o dia 08/12/26 temos: 2 pedido(s)', 'Motoboy = 1', 'Correio = 1', '90002,0 -> Cliente Dois | Motoboy | 11 90000-0002']
        return {'copied_day_types_and_pending': all(line in text for line in has), 'clipboard': text}

    ctx.step(day_types_and_pending_with_phone)
