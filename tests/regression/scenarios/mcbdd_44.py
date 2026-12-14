from regression_api import scenario
from screens_settings import SETTINGS_MASK, OTHER_ID, OTHER_NAME, SHEET_NAME, connect, open_settings, rows, status, use


@scenario(start='launch', changes_settings=True)
def test_using_another_sheet_moves_the_mark(ctx):
    # The Dado: "Outra planilha" in use and "Planilha de teste" saved. Saving a sheet through the screen puts it in use,
    # so connecting "Outra planilha" builds exactly that; the click on Usar of "Planilha de teste" is the Quando.
    def two_sheets_saved(app):
        open_settings(app)
        connect(app, OTHER_ID, OTHER_NAME)
        return {'status': status(app)}

    ctx.step(two_sheets_saved, mask_ids=SETTINGS_MASK)
    ctx.step(lambda a: use(a, SHEET_NAME), mask_ids=SETTINGS_MASK)

    def only_the_test_sheet_in_use(app):
        table = {r['name']: r for r in rows(app)}
        return {'only_the_test_sheet_is_in_use': table[SHEET_NAME]['in_use'] and not table[OTHER_NAME]['in_use'] and not table[SHEET_NAME]['can_use'] and table[OTHER_NAME]['can_use'],
                'rows': [(r['name'], r['in_use'], r['can_use']) for r in table.values()]}

    ctx.step(only_the_test_sheet_in_use, mask_ids=SETTINGS_MASK)
    ctx.step(lambda a: {'status_shows_the_test_sheet': f'Planilha selecionada: {SHEET_NAME}' in status(a), 'status': status(a)}, mask_ids=SETTINGS_MASK)
