import netmock
import reading
from netmock import OTHER_ID, OTHER_NAME, SHEET_ID, SHEET_NAME, SIMULATION
from regression_api import scenario
from screens_settings import SETTINGS_MASK, account_file, close_the_window, connect, open_settings, select_certificate, settings_state, use

SHEETS = [(SHEET_NAME, SHEET_ID, True), (OTHER_NAME, OTHER_ID, False)]


@scenario(start='launch', changes_settings=True, environment=netmock.prepared(ready='Credenciais', certificate='', sheets=(), active=''))
def test_closing_and_opening_the_app_keeps_everything(ctx):
    before = {}

    def configured_through_the_screen(app):
        open_settings(app)
        select_certificate(app, account_file('valid.json'))
        connect(app, SHEET_ID, SHEET_NAME)
        connect(app, OTHER_ID, OTHER_NAME)
        use(app, SHEET_NAME)
        before.update(settings_state(app))
        if before['sheets'] != SHEETS or reading.compact('valid.json') not in reading.compact(before['certificate']) or 'Configurado' not in before['certificate']:
            raise AssertionError(f'the Dado was not reached: {before}')
        return {'state': dict(before)}

    ctx.step(configured_through_the_screen, mask_ids=SETTINGS_MASK)

    def close_and_open(app):
        close_the_window(app)
        app.launch(SIMULATION.environment(), 'Planilha selecionada')  # the data folder stays as the app left it

    ctx.step(close_and_open)

    def unchanged(app):
        after = settings_state(app)
        return {'certificate_sheets_and_the_one_in_use_unchanged': after == before, 'before': before, 'after': after}

    ctx.step(unchanged, mask_ids=SETTINGS_MASK)
