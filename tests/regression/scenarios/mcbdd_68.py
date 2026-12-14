from regression_api import scenario
from screens_meta import can_send, note, notice, open_meta, search, send
from screens_meta_world import ORDER, SIMULATION, WORLD

UNAVAILABLE = 'Não foi possível falar com a Meta. Tente novamente em instantes.'


@scenario(start='launch', changes_settings=True, environment=WORLD)
def test_meta_down_shows_the_reason_and_the_order_stays_sendable(ctx):
    def found_while_meta_is_down(app):
        open_meta(app)
        search(app, '91001,0')
        SIMULATION.control(meta='down')

    ctx.step(found_while_meta_is_down, mask_ids=ORDER)
    seen = {}

    def send_then_search_again(app):
        send(app)
        seen['failure'] = (notice(app), note(app))
        ctx.photo('falha', ORDER)
        search(app, '91001,0')

    ctx.step(send_then_search_again, mask_ids=ORDER)
    ctx.step(lambda a: {'send_failed_with_the_reason': seen['failure'] == ('Não foi possível enviar', UNAVAILABLE), 'failure': seen['failure']}, mask_ids=ORDER)
    ctx.step(lambda a: {'ready_again_and_send_enabled': notice(a) == 'Pronto para enviar' and can_send(a), 'notice': notice(a)}, mask_ids=ORDER)
