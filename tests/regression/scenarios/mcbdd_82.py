import netmock
from regression_api import scenario
from screens import DATES
from screens_opening import consult_and_wait_for_the_error, error_and_empty_screen


@scenario(start='launch', changes_settings=True, environment=netmock.prepared(certificate='refused'))
def test_opening_with_a_stored_certificate_that_is_refused(ctx):
    ctx.step(lambda a: None, DATES)  # Dado: the stored certificate has a key the app cannot load
    usable = {}

    def open_products_and_consult(app):
        usable['window'] = app.window.is_visible() and 'sidebar.item.products' in app.ids()
        consult_and_wait_for_the_error(app, 'Erro DS18')

    ctx.step(open_products_and_consult, dialog='Erro DS18')
    ctx.step(lambda a: {'window_opens_and_is_usable': usable['window']}, dialog='Erro DS18')
    ctx.step(lambda a: {'ds18_error_and_empty_screen': error_and_empty_screen(a, 'Erro DS18')['ok'], 'dialog': error_and_empty_screen(a, 'Erro DS18')['dialog']}, dialog='Erro DS18')
