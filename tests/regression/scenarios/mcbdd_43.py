import reading
from regression_api import scenario
from screens import open_products, query, set_period
from screens_settings import (ACCOUNT, OTHER_ID, OTHER_NAME, SETTINGS_MASK, SHEET_NAME, certificate_file, certificate_rows, clear_certificate, connect,
                              open_settings, remove, rows, select_certificate, status)

CERTIFICATE = 'cert.json'


@scenario(start='launch', changes_settings=True)
def test_first_setup_leaves_the_app_ready(ctx):
    def start_without_certificate_and_sheet(app):
        open_settings(app)
        clear_certificate(app)
        remove(app, SHEET_NAME)
        return {'status': status(app)}

    ctx.step(start_without_certificate_and_sheet, mask_ids=SETTINGS_MASK)
    ctx.step(lambda a: select_certificate(a, certificate_file(CERTIFICATE)), mask_ids=SETTINGS_MASK)
    ctx.step(lambda a: connect(a, OTHER_ID, OTHER_NAME), mask_ids=SETTINGS_MASK)

    def certificate_with_account_and_file(app):
        text = ' '.join(certificate_rows(app))
        return {'certificate_configured_with_account_and_file': 'Configurado' in text and ACCOUNT in text and reading.compact(CERTIFICATE) in reading.compact(text), 'certificate': text}

    ctx.step(certificate_with_account_and_file, mask_ids=SETTINGS_MASK)

    def other_sheet_in_use(app):
        table = [(r['name'], r['in_use']) for r in rows(app)]
        return {'other_sheet_in_use': table == [(OTHER_NAME, True)] and f'Planilha selecionada: {OTHER_NAME}' in status(app), 'table': table, 'status': status(app)}

    ctx.step(other_sheet_in_use, mask_ids=SETTINGS_MASK)

    def products_query_brings_orders(app):
        open_products(app)
        set_period(app, '07/12/2026', '13/12/2026')
        query(app)
        return {'products_query_brings_orders': int(app.text_of('products.stat_orders.value')) > 0}

    ctx.step(products_query_brings_orders)
