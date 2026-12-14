import netmock
from netmock import SIMULATION
from regression_api import scenario
from screens import DATES
from screens_opening import BUSY, consult_and_wait_for_the_error, error_and_empty_screen

# A certificate and a sheet are stored; the certificate is unreadable: it holds a key the app cannot load. (Google refusing a loadable
# certificate gives another error, DS08, so that world is not this scenario's.)
WORLD = netmock.prepared(certificate='unreadable')


@scenario(start='launch', changes_settings=True, environment=WORLD)
def test_opening_with_a_stored_certificate_that_is_unreadable(ctx):
    def stored_certificate_and_sheet(app):
        return {'stored': SIMULATION.assert_certificate_and_sheet_stored()}

    ctx.step(stored_certificate_and_sheet, DATES)
    usable = {}

    def open_products_and_consult(app):
        usable['window'] = app.window.is_visible() and 'sidebar.item.products' in app.ids()
        consult_and_wait_for_the_error(app, 'Erro DS18')

    ctx.step(open_products_and_consult, dialog='Erro DS18', mask_ids=BUSY)
    ctx.step(lambda a: {'window_opens_and_is_usable': usable['window']}, dialog='Erro DS18', mask_ids=BUSY)
    ctx.step(lambda a: error_and_empty_screen(a, 'Erro DS18'), dialog='Erro DS18', mask_ids=BUSY)
