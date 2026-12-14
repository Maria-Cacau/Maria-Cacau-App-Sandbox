from regression_api import scenario
from screens_meta import can_send, notice, open_meta, search
from screens_meta_world import ORDER, WORLD


@scenario(start='launch', changes_settings=True, environment=WORLD)
def test_an_order_already_sent_shows_the_date_and_is_not_sent_again(ctx):
    ctx.step(open_meta)  # Dado: the fake order 91002,0 was sent on 05/12/2026
    ctx.step(lambda a: search(a, '91002,0'), mask_ids=ORDER)
    ctx.step(lambda a: {'already_sent_on_0512_and_send_disabled': notice(a) == 'Já enviado para a Meta em 05/12/2026' and not can_send(a), 'notice': notice(a), 'can_send': can_send(a)}, mask_ids=ORDER)
