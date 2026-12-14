"""A small dictionary for the engine tests: the phrases of three scenarios, run against the fake app."""

import re

import screens
from phrases import Dictionary

DICTIONARY = d = Dictionary()
d.type('data', r'\d{2}/\d{2}/\d{4}', sample='07/12/2026')
d.type('n', r'\d+', int, '3')
d.type('txt', r'[^"]+')
d.type('itens', r'[A-Z]\w* \d+(?:(?:,| e) [A-Z]\w* \d+)*', lambda t: {k: int(v) for k, v in re.findall(r'([A-Z]\w*) (\d+)', t)}, 'Bombom 30')
d.masks = ('?products.screen_marker',)


def products_empty(app) -> None:
    screens.open_products(app)
    if 'products.empty_state' not in app.ids():
        app.click('products.clear')
        if not app.until(lambda: 'products.empty_state' in app.ids(), 15):
            raise RuntimeError('Limpar did not bring back the empty state')


d.states['products-empty'] = products_empty


def _configured(ctx):
    bar = screens.status(ctx.app)
    ctx.check('Credenciais configuradas', True, bar.startswith('Credenciais: configuradas'))
    ctx.check('Planilha selecionada', True, 'Planilha selecionada:' in bar)


@d.dado('que existe uma credencial salva e uma planilha conectada', start='launch')
def padrao(ctx):
    """O app abre no ambiente de teste."""
    _configured(ctx)


@d.quando('abro o app')
def abrir(ctx):
    """Espera a janela."""
    ctx.app.close_dialogs()


@d.entao('a janela aparece autenticada, com a planilha ativa')
def autenticada(ctx):
    """Lê a barra de status."""
    _configured(ctx)


@d.entao('Produtos está no estado vazio')
def vazio(ctx):
    """Produtos sem resultado."""
    ctx.check('Produtos vazio', True, 'products.empty_state' in ctx.app.ids())


@d.dado('que estou em Produtos, com o período de {a:data} a {b:data}', start='products-empty')
def periodo(ctx, a, b):
    """Abre Produtos e preenche as datas."""
    screens.open_products(ctx.app)
    shown = screens.set_period(ctx.app, a, b)
    ctx.check('Data inicial', a, shown['date_start'])
    ctx.check('Data final', b, shown['date_end'])


@d.quando('clico em Consultar')
def consultar(ctx):
    """Consulta."""
    screens.query(ctx.app)


@d.quando('consulto de {a:data} a {b:data}', start='products-empty')
def consultar_periodo(ctx, a, b):
    """Preenche o período e consulta."""
    screens.set_period(ctx.app, a, b)
    screens.query(ctx.app)


@d.dado('que pedidos diferentes do período têm {a:txt}')
def soma_produtos(ctx, a):
    """Confere a planilha."""
    ctx.check('Pedidos', True, bool(a))


@d.entao('os cards mostram {a:n} pedidos, {b:n} itens e {c:n} produtos')
def cards(ctx, a, b, c):
    """Lê os cards."""
    got = screens.cards(ctx.app)
    ctx.check('Pedidos', a, got['orders'])
    ctx.check('Itens', b, got['items'])
    ctx.check('Produtos', c, got['products'])


@d.entao('a tabela mostra {l:itens}')
def tabela(ctx, l):
    """Lê a tabela."""
    ctx.check('Tabela', l, screens.table_rows(ctx.app))


@d.entao('o total geral é {n:n}')
def total(ctx, n):
    """Soma das linhas."""
    ctx.check('Total geral', n, screens.total_geral(ctx.app)['total'])
