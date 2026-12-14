"""Phrases that mean the same on more than one screen."""

from screens import current_screen, status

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


@d.entao('a barra de status mostra "{t:txt}"', alias=('a barra mostra "{t:txt}"',))
def barra(ctx, t):
    """A barra de status traz o texto."""
    bar = status(ctx.app)
    ctx.check('Barra de status', t, bar, t in bar)


@d.dado('que há pedidos em {dias:dias}')
def pedidos_em_dias(ctx, dias):
    """Confere na planilha falsa que há pedidos nesses dias."""
    for day in dias:
        ctx.check(f'Pedidos em {day[:5]} na planilha', True, bool([o for o in world.orders() if o['data'] == day]))
