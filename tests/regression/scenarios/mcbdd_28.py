from regression_api import scenario
from screens_deliveries import DATE, cards, open_deliveries, query_day

DAY = '08/12/2026'  # two orders, one of them still owing


@scenario(start='deliveries-empty')
def test_pending_order_counts_in_the_delivery_total(ctx):
    ctx.step(open_deliveries, (DATE,))
    ctx.step(lambda a: {'day': query_day(a, DAY)})
    ctx.step(lambda a: {'deliveries_total_2': cards(a)['total'] == 2})
    ctx.step(lambda a: {'pending_payments_1': cards(a)['pending'] == 1})
