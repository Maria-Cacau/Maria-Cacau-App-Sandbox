from regression_api import scenario
from screens_deliveries import DATE, cards, open_deliveries, pending_rows, query_day

DAY = '11/01/2027'  # missing R$ 80,00, R$ 0,01, R$ 0,00 and one order paid R$ 20,00 over


@scenario(start='deliveries-empty')
def test_pending_only_when_more_than_zero_is_missing(ctx):
    ctx.step(open_deliveries, (DATE,))
    ctx.step(lambda a: {'day': query_day(a, DAY)})

    def two_pendings(app):
        values = [r['value'] for r in pending_rows(app)]
        return {'two_pendings_80_and_001': cards(app)['pending'] == 2 and values == ['R$ 80,00', 'R$ 0,01'], 'values': values}

    ctx.step(two_pendings)
