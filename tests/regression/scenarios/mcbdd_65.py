from regression_api import scenario
from screens_meta import can_send, notice, open_meta, search
from screens_meta_world import NO_DATE_ORDER, WORLD


@scenario(start='launch', changes_settings=True, environment=WORLD)
def test_an_order_without_a_first_payment_date_cannot_be_sent(ctx):
    ctx.step(open_meta)
    ctx.step(lambda a: search(a, '91005,0'), mask_ids=NO_DATE_ORDER)
    ctx.step(lambda a: {'no_payment_date_and_send_disabled': notice(a) == 'Sem data do 1º pagamento — não é possível enviar' and not can_send(a), 'notice': notice(a)}, mask_ids=NO_DATE_ORDER)
