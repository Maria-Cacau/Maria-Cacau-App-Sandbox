"""What the opening scenarios share: consulting Produtos on an app that cannot reach the sheet."""

from screens import open_products, set_period, wait_dialog

WEEK = ('07/12/2026', '13/12/2026')
BUSY = ('products.query',)  # while the error dialog is open the button keeps its animated spinner


def consult_and_wait_for_the_error(app, code: str) -> None:
    open_products(app)
    set_period(app, *WEEK)
    app.click('products.query')
    wait_dialog(app, code)


def error_and_empty_screen(app, code: str) -> dict:
    """What the Então line promises: the dialog with the error code is open and the screen is still empty."""
    texts = wait_dialog(app, code)
    return {'ds18_error_and_empty_screen': any(code in t for t in texts) and 'products.empty_state' in app.ids(), 'dialog': texts}
