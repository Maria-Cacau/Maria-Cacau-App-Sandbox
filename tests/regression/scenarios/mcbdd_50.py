from regression_api import scenario
from screens_settings import SETTINGS_MASK, OTHER_ID, OTHER_NAME, SHEET_NAME, connect, open_settings, rows, status


@scenario(start='launch', changes_settings=True)
def test_connecting_a_new_sheet_puts_it_in_use(ctx):
    def test_sheet_in_use(app):
        open_settings(app)
        table = [(r['name'], r['in_use']) for r in rows(app)]
        if table != [(SHEET_NAME, True)]:
            raise AssertionError(f'expected only the test sheet, in use: {table}')
        return {'rows': table}

    ctx.step(test_sheet_in_use, mask_ids=SETTINGS_MASK)
    ctx.step(lambda a: connect(a, OTHER_ID, OTHER_NAME), mask_ids=SETTINGS_MASK)

    def other_in_use_with_its_name_in_the_bar(app):
        table = {r['name']: r['in_use'] for r in rows(app)}
        return {'other_in_use_with_its_name_in_the_status': table == {SHEET_NAME: False, OTHER_NAME: True} and f'Planilha selecionada: {OTHER_NAME}' in status(app), 'rows': table, 'status': status(app)}

    ctx.step(other_in_use_with_its_name_in_the_bar, mask_ids=SETTINGS_MASK)
    ctx.step(lambda a: {'connect_form_closed': 'settings.connect_form' not in a.ids()}, mask_ids=SETTINGS_MASK)
