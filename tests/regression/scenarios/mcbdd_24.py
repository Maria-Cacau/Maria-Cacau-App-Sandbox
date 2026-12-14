from regression_api import scenario
from screens_deliveries import DATE, cards, chart, open_deliveries, query_day

DAY = '11/01/2027'  # the fake sheet: 2 Retirada, 1 Motoboy, 2 Sedex


@scenario(start='deliveries-empty')
def test_chart_counts_orders_by_delivery_type(ctx):
    ctx.step(open_deliveries, (DATE,))
    ctx.step(lambda a: {'day': query_day(a, DAY)})
    bars = {}
    ctx.step(lambda a: bars.update(chart(a)) or {'chart_by_delivery_type': bars == {'Retirada': 2, 'Sedex': 2, 'Motoboy': 1}, 'chart': bars})
    ctx.step(lambda a: {'deliveries_total_5': cards(a)['total'] == 5})
