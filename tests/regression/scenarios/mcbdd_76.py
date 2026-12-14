from regression_api import scenario
from screens import wait_dialog
from screens_meta import can_send, notice, open_meta, search
from screens_meta_world import ORDER, SIMULATION, WORLD


@scenario(start='launch', changes_settings=True, environment=WORLD)
def test_a_failed_search_empties_the_screen(ctx):
    def order_on_screen_and_sheet_down(app):
        open_meta(app)
        search(app, '91001,0')
        if notice(app) != 'Pronto para enviar':
            raise AssertionError(f'expected the order on the screen, the situation is {notice(app)!r}')
        SIMULATION.control(sheets='drop')

    ctx.step(order_on_screen_and_sheet_down, mask_ids=ORDER)

    def search_while_the_sheet_is_down(app):
        from screens import paste_into
        paste_into(app, 'meta.number.field', '91003,0')
        app.click('meta.search')
        wait_dialog(app, 'Erro DS06')

    ctx.step(search_while_the_sheet_is_down, dialog='Erro DS06', mask_ids=ORDER + ('?meta.search',))

    def dialog_and_empty_screen(app):
        texts = wait_dialog(app, 'Erro DS06')
        return {'ds06_dialog_and_empty_screen': any('Erro DS06' in t for t in texts) and 'meta.empty_state' in app.ids() and not can_send(app), 'dialog': texts}

    ctx.step(dialog_and_empty_screen, dialog='Erro DS06', mask_ids=ORDER + ('?meta.search',))
