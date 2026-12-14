from regression_api import scenario
from screens_deliveries import DATE, NO_PENDING, cards, open_deliveries, query_day

DAY = '07/12/2026'  # the only order of the day is paid


@scenario(start='deliveries-empty')
def test_a_day_without_pending_payments_says_so(ctx):
    ctx.step(open_deliveries, (DATE,))
    ctx.step(lambda a: {'day': query_day(a, DAY)})

    def message_instead_of_the_table(app):
        ids = app.ids()
        return {'no_pending_message': NO_PENDING in ids and app.text_of(NO_PENDING) == 'Sem nenhuma pendência' and 'deliveries.table' not in ids}

    ctx.step(message_instead_of_the_table)
    ctx.step(lambda a: {'deliveries_total_1': cards(a)['total'] == 1})
