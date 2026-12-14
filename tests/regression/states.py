"""Start states a scenario can declare besides a fresh launch: each function puts the open app back in that state."""

import screens
import screens_deliveries


def products_empty(app) -> None:
    """Produtos open with no result: the Limpar button empties the result and puts the dates back on the current week."""
    screens.open_products(app)
    if 'products.empty_state' not in app.ids():
        app.click('products.clear')
        if not app.until(lambda: 'products.empty_state' in app.ids(), 15):
            raise RuntimeError('Limpar did not bring back the empty state')


def deliveries_empty(app) -> None:
    """Entregas open with no result."""
    screens_deliveries.open_deliveries(app)
    if screens_deliveries.EMPTY not in app.ids():
        app.click('deliveries.clear')
        if not app.until(lambda: screens_deliveries.EMPTY in app.ids(), 15):
            raise RuntimeError('Limpar did not bring back the empty state of Entregas')


STATES = {'products-empty': products_empty, 'deliveries-empty': deliveries_empty}
