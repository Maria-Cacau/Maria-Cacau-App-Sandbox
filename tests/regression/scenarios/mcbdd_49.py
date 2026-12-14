import netmock
from netmock import OTHER_ID, OTHER_NAME, SHEET_ID, SHEET_NAME, SIMULATION
from regression_api import scenario
from screens_settings import SETTINGS_MASK, certificate_rows, open_settings, sheet_summary, status

WORLD = netmock.prepared(ready='Planilha selecionada', sheets=((SHEET_NAME, SHEET_ID), (OTHER_NAME, OTHER_ID)), active=SHEET_ID)


@scenario(start='launch', changes_settings=True, environment=WORLD)
def test_closing_and_opening_the_app_keeps_everything(ctx):
    before = {}

    def state(app):
        open_settings(app)
        return {'certificate': ' '.join(certificate_rows(app)), 'sheets': sheet_summary(app), 'status': status(app)}

    ctx.step(lambda a: before.update(state(a)) or {'state': dict(before)}, mask_ids=SETTINGS_MASK)

    def close_and_open(app):
        app.launch(SIMULATION.environment(), 'Planilha selecionada')  # the data folder stays as the first run left it

    ctx.step(close_and_open)

    def unchanged(app):
        after = state(app)
        return {'certificate_sheets_and_the_one_in_use_unchanged': after == before and [s[2] for s in after['sheets']] == [True, False], 'before': before, 'after': after}

    ctx.step(unchanged, mask_ids=SETTINGS_MASK)
