"""Phrases that mean the same on more than one screen."""

import re

from scenes.common import current_screen, status

from . import DICTIONARY as d
from . import world

BUTTONS: dict[tuple[str, str], object] = {}  # (screen, button) -> function(ctx); each screen module adds its own


@d.quando('clico em {b:botao}')
def botao(ctx, b):
    """Clica no botão da tela aberta: Consultar, Copiar, Salvar ou Enviar."""
    screen = current_screen(ctx.app)
    if (screen, b) not in BUTTONS:
        raise RuntimeError(f'não há o botão {b} na tela {screen or "aberta"}')
    BUTTONS[(screen, b)](ctx)


def _pieces(bar: str) -> set[str]:
    """The segments of the status bar, the parts of each one ("label: value — id") and the value after a label: the text of a
    scenario is one of them, whole. A label alone ("Planilha selecionada") is not one: it passes with any value."""
    segments = re.split(r'\s{2,}', bar.strip())
    parts = [part for segment in segments for part in segment.split(' — ')]
    return {*segments, *parts, *(part.partition(': ')[2] for part in parts if ': ' in part)}


@d.entao('a barra de status mostra "{t:txt}"', alias=('a barra mostra "{t:txt}"',))
def barra(ctx, t):
    """A barra de status traz o texto, inteiro: um segmento dela ou uma parte de um segmento."""
    bar = status(ctx.app)
    ctx.check('Barra de status', t, bar, t in _pieces(bar))


@d.dado('que há pedidos em {dias:dias}')
def pedidos_em_dias(ctx, dias):
    """Confere na planilha falsa que há pedidos nesses dias."""
    for day in dias:
        ctx.check(f'Pedidos em {day[:5]} na planilha', True, bool([o for o in world.orders() if o['data'] == day]))
