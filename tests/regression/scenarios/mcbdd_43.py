import netmock
import reading
from netmock import OTHER_ID, OTHER_NAME, SIMULATION
from regression_api import scenario
from screens import open_products, query, set_period
from screens_settings import (ACCOUNT, SETTINGS_MASK, account_file, certificate_rows, connect, open_settings, rows, select_certificate, status)

CERTIFICATE = 'cert.json'
NOTHING_STORED = {'certificate': False, 'sheets': [], 'active': ''}


@scenario(start='launch', changes_settings=True, environment=netmock.prepared(ready='Credenciais', certificate='', sheets=(), active=''))
def test_first_setup_leaves_the_app_ready(ctx):
    def nothing_stored(app):
        open_settings(app)
        if SIMULATION.stored() != NOTHING_STORED or status(app) != 'Credenciais não configuradas':
            raise AssertionError(f'the app should start without certificate and sheet: {SIMULATION.stored()} / {status(app)}')
        return {'stored': SIMULATION.stored(), 'status': status(app)}

    ctx.step(nothing_stored, mask_ids=SETTINGS_MASK)
    ctx.step(lambda a: select_certificate(a, account_file(CERTIFICATE)), mask_ids=SETTINGS_MASK)
    ctx.step(lambda a: connect(a, OTHER_ID, OTHER_NAME), mask_ids=SETTINGS_MASK)

    def certificate_with_account_and_file(app):
        text = ' '.join(certificate_rows(app))
        return {'certificate_configured_with_account_and_file': 'Configurado' in text and ACCOUNT in text and reading.compact(CERTIFICATE) in reading.compact(text), 'certificate': text}

    ctx.step(certificate_with_account_and_file, mask_ids=SETTINGS_MASK)

    def other_sheet_in_use(app):
        table = [(r['name'], r['in_use']) for r in rows(app)]
        return {'other_sheet_in_use': table == [(OTHER_NAME, True)] and f'Planilha selecionada: {OTHER_NAME}' in status(app), 'table': table, 'status': status(app)}

    ctx.step(other_sheet_in_use, mask_ids=SETTINGS_MASK)

    def query_uses_what_was_configured(app):
        before = len(SIMULATION.flows())
        open_products(app)
        set_period(app, '07/12/2026', '13/12/2026')
        query(app)
        used = SIMULATION.flows()[before:]
        sheets = [f['path'] for f in used if f['host'] == 'sheets.googleapis.com']
        signed = [f for f in SIMULATION.flows('oauth2.googleapis.com') if f.get('jwt_signature_verified')]
        return {'products_query_brings_orders': int(app.text_of('products.stat_orders.value')) > 0 and bool(sheets) and all(OTHER_ID in p for p in sheets) and bool(signed),
                'sheet_requests': sheets, 'signed_by_the_certificate': len(signed)}

    ctx.step(query_uses_what_was_configured)
