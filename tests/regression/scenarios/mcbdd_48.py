from regression_api import scenario
from screens_settings import SETTINGS_MASK, OTHER_ID, OTHER_NAME, SHEET_NAME, connect, open_settings, remove, rows, status


@scenario(start='launch', changes_settings=True)
def test_removing_the_sheet_in_use_leaves_none_selected(ctx):
    def other_in_use_and_test_sheet_saved(app):
        open_settings(app)
        connect(app, OTHER_ID, OTHER_NAME)
        return {'rows': [(r['name'], r['in_use']) for r in rows(app)]}

    ctx.step(other_in_use_and_test_sheet_saved, mask_ids=SETTINGS_MASK)
    ctx.step(lambda a: remove(a, OTHER_NAME), mask_ids=SETTINGS_MASK)

    def only_the_test_sheet_without_mark(app):
        table = [(r['name'], r['in_use']) for r in rows(app)]
        return {'test_sheet_left_without_mark': table == [(SHEET_NAME, False)], 'rows': table}

    ctx.step(only_the_test_sheet_without_mark, mask_ids=SETTINGS_MASK)
    ctx.step(lambda a: {'status_shows_no_sheet': status(a).endswith('Nenhuma planilha selecionada'), 'status': status(a)}, mask_ids=SETTINGS_MASK)
