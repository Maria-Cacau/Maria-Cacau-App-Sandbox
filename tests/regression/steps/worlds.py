"""The simulated worlds a phrase can ask for: the app in its normal mode, on a data folder seeded with what the phrase says,
talking to Meta, Google and the sheet simulated by netmock."""

import netmock
from plan import World

SHEETS = {netmock.SHEET_NAME: netmock.SHEET_ID, netmock.OTHER_NAME: netmock.OTHER_ID}  # the sheets the simulation serves, in the order it saves them


def world(**seed) -> World:
    """The world for these `netmock.prepared` arguments; two phrases that give equal arguments ask for the same world."""
    return World(tuple(sorted(seed.items())), netmock.prepared(**seed))


def sheets(*names: str, active: str, ready: str = 'Planilha selecionada', **seed) -> World:
    """A world whose data folder holds these sheets (saved in the simulation's own order), the one in use among them."""
    return world(ready=ready, sheets=tuple((n, i) for n, i in SHEETS.items() if n in names), active=SHEETS[active], **seed)


META = world(ready='Planilha selecionada')
