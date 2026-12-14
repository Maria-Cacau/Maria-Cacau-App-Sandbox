import netmock
from netmock import SHEET_ID, SHEET_NAME, SIMULATION
from regression_api import scenario
from screens import DATES
from screens_opening import BUSY, consult_and_wait_for_the_error, error_and_empty_screen

# A certificate and a sheet are stored, and Google (simulated) refuses the certificate.
WORLD = netmock.prepared(control={'google': 'invalid'})


@scenario(start='launch', changes_settings=True, environment=WORLD)
def test_opening_with_a_stored_certificate_that_is_refused(ctx):
    def stored_certificate_and_sheet(app):
        stored = SIMULATION.stored()
        if not stored['certificate'] or stored['sheets'] != [(SHEET_NAME, SHEET_ID)] or stored['active'] != SHEET_ID:
            raise AssertionError(f'the Dado needs a stored certificate and sheet: {stored}')
        return {'stored': stored}

    ctx.step(stored_certificate_and_sheet, DATES)
    usable = {}

    def open_products_and_consult(app):
        usable['window'] = app.window.is_visible() and 'sidebar.item.products' in app.ids()
        consult_and_wait_for_the_error(app, 'Erro DS18')

    ctx.step(open_products_and_consult, dialog='Erro DS18', mask_ids=BUSY)

    def refused_by_google(app):
        refusals = [f for f in SIMULATION.flows('oauth2.googleapis.com') if f['scenario'] == 'google-oauth:invalid']
        return {'window_opens_and_is_usable': usable['window'] and bool(refusals), 'oauth_refusals': len(refusals)}

    ctx.step(refused_by_google, dialog='Erro DS18', mask_ids=BUSY)
    ctx.step(lambda a: error_and_empty_screen(a, 'Erro DS18'), dialog='Erro DS18', mask_ids=BUSY)
