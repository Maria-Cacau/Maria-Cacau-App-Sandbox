"""What the Meta scenarios share: the world they run in (the app on a seeded data folder, simulated services) and the
sentences the screen prints."""

import datetime

import netmock
from netmock import SIMULATION, today
from screens_meta import short

# Every Meta scenario starts the installed app in its normal mode on a data folder that holds a certificate, the
# test sheet and the Meta credentials; Meta, Google and the sheet answer from a local simulation, anything else is blocked.
WORLD = netmock.prepared(ready='Planilha selecionada')


# What a screenshot must not compare: the order's details show the payment date (set from today), the situation of a sent order
# shows the day it was sent. Both are asserted from the tree; the masks keep the reference images valid on any day.
ORDER = ('?meta.order',)
DATED = ('?meta.order', '?meta.notice')


def sent_today() -> str:
    return f'Enviado para a Meta em {short(today())}'


def outside_window(days_ago: int) -> str:
    return f'Fora do prazo da Meta — pagamento em {short(today() - datetime.timedelta(days=days_ago))}, limite de 7 dias'


def meta_posts() -> list[dict]:
    """What Meta received."""
    return SIMULATION.meta_events()


def settle_posts(app, expected: int, seconds: float = 4) -> list[dict]:
    """The posts Meta received once no more arrive: waits for `expected`, then a moment more for an extra one to show."""
    app.until(lambda: len(meta_posts()) >= expected, 10)
    app.until(lambda: len(meta_posts()) > expected, seconds)
    return meta_posts()
