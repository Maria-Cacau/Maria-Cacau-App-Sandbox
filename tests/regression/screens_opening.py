"""What the opening scenarios share: consulting Produtos on an app that cannot reach the sheet."""

from screens import open_products, set_period, wait_dialog

WEEK = ('07/12/2026', '13/12/2026')


def consult_and_wait_for_the_error(app, code: str) -> None:
    open_products(app)
    set_period(app, *WEEK)
    app.click('products.query')
    wait_dialog(app, code)


def error_and_empty_screen(app, code: str) -> dict:
    texts = wait_dialog(app, code)
    return {'dialog': texts, 'ok': any(code in t for t in texts) and 'products.empty_state' in app.ids()}
