from regression_api import scenario
from screens_meta import can_send, note, notice, open_meta, search, send
from screens_meta_world import ORDER, WORLD, meta_posts


@scenario(start='launch', changes_settings=True, environment=WORLD)
def test_a_zero_total_order_can_be_searched_but_not_sent(ctx):
    ctx.step(open_meta)  # Dado: the fake order 91009,0 has a total of R$ 0,00
    seen = {}

    def search_then_send(app):
        search(app, '91009,0')
        seen['found'] = (notice(app), can_send(app))
        ctx.photo('busca', ORDER)
        send(app)

    ctx.step(search_then_send, mask_ids=ORDER)
    ctx.step(lambda a: {'found_with_send_enabled': seen['found'][1], 'notice': seen['found'][0]}, mask_ids=ORDER)

    def refused_and_nothing_sent(app):
        return {'zero_total_refused_and_nothing_sent': notice(app) == 'Não foi possível enviar' and 'Valor total zerado — pedido provavelmente cancelado' in (note(app) or '') and meta_posts() == [],
                'notice': notice(app), 'note': note(app)}

    ctx.step(refused_and_nothing_sent, mask_ids=ORDER)
