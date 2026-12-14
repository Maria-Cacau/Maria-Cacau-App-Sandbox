from regression_api import scenario
from screens_deliveries import DATE, cards, chart, open_deliveries, pending_rows, query_day

DAY = '11/01/2027'


@scenario(start='deliveries-empty')
def test_cards_chart_and_table_agree(ctx):
    ctx.step(open_deliveries, (DATE,))
    ctx.step(lambda a: {'day': query_day(a, DAY)})
    bars = {}
    ctx.step(lambda a: bars.update(chart(a)) or {'chart_sum_is_the_total': sum(bars.values()) == cards(a)['total'], 'chart': bars, 'cards': cards(a)})
    ctx.step(lambda a: {'pending_card_is_the_table_rows': cards(a)['pending'] == len(pending_rows(a))})
    ctx.step(lambda a: {'carriers_card_is_the_bars': cards(a)['carriers'] == len(bars)})
