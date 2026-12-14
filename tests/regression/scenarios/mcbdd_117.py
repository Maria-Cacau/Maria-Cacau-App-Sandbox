import time

import netmock
from netmock import OTHER_ID, OTHER_NAME, SHEET_ID, SHEET_NAME, SIMULATION
from regression_api import scenario
from screens_settings import SETTINGS_MASK, open_settings, row_button, rows, status

# "Planilha de teste" in use and "Outra planilha" saved, in the data folder the app reads when it opens.
WORLD = netmock.prepared(ready='Planilha selecionada', sheets=((SHEET_NAME, SHEET_ID), (OTHER_NAME, OTHER_ID)), active=SHEET_ID)


def only_the_test_sheet_in_use(app) -> bool:
    table = {r['name']: r for r in rows(app)}
    return (list(table) == [SHEET_NAME, OTHER_NAME] and table[SHEET_NAME]['in_use'] and not table[OTHER_NAME]['in_use']
            and not table[SHEET_NAME]['can_use'] and table[OTHER_NAME]['can_use'])


@scenario(start='launch', changes_settings=True, environment=WORLD)
def test_using_the_sheet_already_in_use_changes_nothing(ctx):
    def test_sheet_in_use_and_the_other_saved(app):
        open_settings(app)
        return {'dado_reached': only_the_test_sheet_in_use(app) and SIMULATION.stored()['active'] == SHEET_ID}

    ctx.step(test_sheet_in_use_and_the_other_saved, mask_ids=SETTINGS_MASK)

    def click_use_on_the_test_sheet(app):
        row_button(app, SHEET_NAME, 'use')  # the button is disabled: the click must do nothing
        time.sleep(2)
        return {'clicked_use': True}

    ctx.step(click_use_on_the_test_sheet, mask_ids=SETTINGS_MASK)

    def nothing_changed(app):
        stored = SIMULATION.stored()
        return {'only_the_test_sheet_is_in_use': only_the_test_sheet_in_use(app) and stored['active'] == SHEET_ID
                and stored['sheets'] == [(SHEET_NAME, SHEET_ID), (OTHER_NAME, OTHER_ID)],
                'rows': [(r['name'], r['in_use'], r['can_use']) for r in rows(app)], 'stored': stored}

    ctx.step(nothing_changed, mask_ids=SETTINGS_MASK)
    ctx.step(lambda a: {'status_shows_the_test_sheet': f'Planilha selecionada: {SHEET_NAME}' in status(a), 'status': status(a)}, mask_ids=SETTINGS_MASK)
