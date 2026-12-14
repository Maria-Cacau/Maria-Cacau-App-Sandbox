from regression_api import scenario
from screens_deliveries import DATE, cards, chart, open_deliveries, query_day

DAY = '08/12/2026'  # the fake sheet has orders on 07/12 (Retirada), 08/12 (Motoboy, Correio) and 15/12 (Motoboy)


@scenario(start='deliveries-empty')
def test_only_the_queried_day_counts(ctx):
    ctx.step(open_deliveries, (DATE,))
    ctx.step(lambda a: {'day': query_day(a, DAY)})
    bars = {}
    ctx.step(lambda a: bars.update(chart(a)) or {'two_deliveries_motoboy_correio': cards(a)['total'] == 2 and bars == {'Motoboy': 1, 'Correio': 1}, 'chart': bars})
