import netmock
from netmock import SIMULATION
from regression_api import scenario
from screens_settings import SETTINGS_MASK, OTHER_ID, OTHER_NAME, SHEET_ID, SHEET_NAME, fill_form, link, open_form, open_settings, rows


def field_error(app, field: str) -> str | None:
    """The text of the error under a field of the connect form; None while no error is showing."""
    shown = f'settings.{field}.error'
    return app.text_of(shown) if shown in app.ids() else None


@scenario(start='launch', changes_settings=True, environment=netmock.prepared(ready='Planilha selecionada'))
def test_invalid_link_or_empty_name_show_the_error_on_the_field(ctx):
    ctx.step(lambda a: (open_settings(a), open_form(a))[1], mask_ids=SETTINGS_MASK)
    seen = {}

    def save_with_a_bad_link(app):
        fill_form(app, 'not a spreadsheet link', OTHER_NAME)
        app.click('settings.connect_save')
        app.until(lambda: field_error(app, 'link'), 10)
        seen['link_error'] = field_error(app, 'link')
        ctx.photo('link', SETTINGS_MASK)

    def save_with_an_empty_name(app):
        fill_form(app, link(OTHER_ID), '')
        app.click('settings.connect_save')
        app.until(lambda: field_error(app, 'name'), 10)
        seen['name_error'] = field_error(app, 'name')
        seen['link_error_after'] = field_error(app, 'link')

    ctx.step(save_with_a_bad_link, mask_ids=SETTINGS_MASK)
    ctx.step(save_with_an_empty_name, mask_ids=SETTINGS_MASK)
    ctx.step(lambda a: {'errors_on_link_then_name': bool(seen['link_error']) and bool(seen['name_error']) and seen['link_error_after'] is None, 'errors': seen}, mask_ids=SETTINGS_MASK)

    def form_open_nothing_saved(app):
        table = [(r['name'], r['in_use']) for r in rows(app)]
        stored = SIMULATION.stored()  # what the app really saved, not the table the screen kept
        return {'form_open_and_nothing_saved': 'settings.connect_form' in app.ids() and table == [(SHEET_NAME, True)] and stored['sheets'] == [(SHEET_NAME, SHEET_ID)],
                'rows': table, 'stored': stored}

    ctx.step(form_open_nothing_saved, mask_ids=SETTINGS_MASK)
