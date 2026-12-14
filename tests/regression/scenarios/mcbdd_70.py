from regression_api import scenario
from screens_meta import can_send, note, notice, open_meta, search, send
from screens_meta_world import ORDER, SIMULATION, WORLD

REFUSED = 'A Meta recusou o envio deste pedido.'


@scenario(start='launch', changes_settings=True, environment=WORLD)
def test_an_order_refused_by_meta_is_not_shown_as_sent(ctx):
    def found_while_meta_refuses(app):
        open_meta(app)
        search(app, '91001,0')
        SIMULATION.control(meta='refuse')

    ctx.step(found_while_meta_refuses, mask_ids=ORDER)
    seen = {}

    def send_then_search_again(app):
        send(app)
        seen['failure'] = (notice(app), note(app))
        ctx.photo('falha', ORDER)
        search(app, '91001,0')

    ctx.step(send_then_search_again, mask_ids=ORDER)
    ctx.step(lambda a: {'send_failed_with_the_reason': seen['failure'] == ('Não foi possível enviar', REFUSED), 'failure': seen['failure']}, mask_ids=ORDER)
    ctx.step(lambda a: {'refused_and_send_disabled': notice(a) == 'A Meta recusou este pedido' and not can_send(a), 'notice': notice(a)}, mask_ids=ORDER)
