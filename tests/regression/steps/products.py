"""Produtos: consultar um período, os cards, a tabela, as abas Por Dia e Por Pedido, copiar e salvar."""

from scenes.common import (FILES, cards, choose_file, copied, day_groups,
                           open_products, open_tab, order_groups, query,
                           set_period, table_rows, total_geral)

from . import DICTIONARY as d
from . import world
from .common import BUTTONS

SAVED = FILES / 'resumo-produtos.txt'
TABS = {'Por Dia': 'products.day.', 'Por Pedido': 'products.order.'}


def products_empty(app) -> None:
    """Produtos open with no result: Limpar empties the result and puts the dates back on the current week."""
    open_products(app)
    if 'products.empty_state' not in app.ids():
        app.click('products.clear')
        if not app.until(lambda: 'products.empty_state' in app.ids(), 15):
            raise RuntimeError('Limpar did not bring back the empty state')


d.states['products-empty'] = products_empty


def _period(ctx, start: str, end: str) -> None:
    shown = set_period(ctx.app, start, end)
    ctx.check('Data inicial', start, shown['date_start'])
    ctx.check('Data final', end, shown['date_end'])
    ctx.mem['period'] = (start, end)


@d.dado('que estou em Produtos, com o período de {a:data} a {b:data}', start='products-empty')
def periodo(ctx, a, b):
    """Abre Produtos e preenche as duas datas, sem consultar."""
    open_products(ctx.app)
    _period(ctx, a, b)


@d.dado('que consultei Produtos de {a:data} a {b:data}', alias=('que consultei de {a:data} a {b:data}',), start='products-empty')
def consultado(ctx, a, b):
    """Abre Produtos, preenche o período e consulta."""
    open_products(ctx.app)
    _period(ctx, a, b)
    query(ctx.app)


@d.quando('consulto Produtos de {a:data} a {b:data}', alias=('consulto de {a:data} a {b:data}',), start='products-empty')
def consultar_periodo(ctx, a, b):
    """Abre Produtos, preenche o período e consulta."""
    open_products(ctx.app)
    _period(ctx, a, b)
    query(ctx.app)


@d.quando('consulto Produtos', start='launch')
def consultar(ctx):
    """Consulta Produtos com o período que já está nos campos; espera o resultado ou um diálogo de erro."""
    open_products(ctx.app)
    ctx.app.click('products.query')
    ctx.app.until(lambda: 'products.empty_state' not in ctx.app.ids() or ctx.app.dialogs(), 30)


@d.quando('consulto o dia desse pedido', start='products-empty')
def consultar_dia_do_pedido(ctx):
    """Consulta só o dia de entrega do pedido que o Dado descreveu (a data vem da planilha falsa)."""
    day = ctx.mem['orders'][0]['data']
    open_products(ctx.app)
    _period(ctx, day, day)
    query(ctx.app)


@d.quando('consulto o período dos dois', start='products-empty')
def consultar_periodo_dos_dois(ctx):
    """Consulta do primeiro ao último dia de entrega dos pedidos que o Dado descreveu (as datas vêm da planilha falsa)."""
    days = sorted((world.day(o['data']) for o in ctx.mem['orders']))
    open_products(ctx.app)
    _period(ctx, days[0].strftime(world.FORMAT), days[-1].strftime(world.FORMAT))
    query(ctx.app)


@d.quando('abro a aba {a:aba}[ e depois a aba {b:aba}]', alias=('abro as abas {a:aba} e {b:aba}',), start='products-empty')
def aba(ctx, a, b=None):
    """Abre a aba (ou as duas, em ordem) e guarda o que cada uma mostra."""
    app, seen = ctx.app, ctx.mem.setdefault('seen', {})
    if 'summary' not in seen:
        seen['summary'] = {'cards': cards(app), 'table': total_geral(app)['total']}
    for name in (a, b):
        if name:
            open_tab(app, name, TABS[name])
            seen[name] = day_groups(app) if name == 'Por Dia' else order_groups(app)


def _save(ctx):
    FILES.mkdir(parents=True, exist_ok=True)
    SAVED.unlink(missing_ok=True)
    ctx.app.click('products.save')


BUTTONS[('products', 'consultar')] = lambda ctx: query(ctx.app)
BUTTONS[('products', 'copiar')] = lambda ctx: ctx.mem.update(copied=copied(ctx.app, 'products.copy'))
BUTTONS[('products', 'salvar')] = _save


@d.quando('escolho um arquivo')
def escolher_arquivo(ctx):
    """Responde o diálogo de arquivo do Windows com o arquivo da execução e espera ele existir."""
    choose_file(ctx.app, SAVED)
    if not ctx.app.until(lambda: SAVED.is_file() and SAVED.stat().st_size > 0, 15):
        raise RuntimeError(f'{SAVED} was not created; open dialogs: {ctx.app.dialogs()}')


PERIOD_PHRASES = ('products.periodo', 'products.consultado', 'products.consultar_periodo')


def _scenario_period(ctx) -> tuple[str, str]:
    """The period the scenario consults, read from its own lines: a Dado that talks about "o período" comes before the line that sets it."""
    for line in ctx.lines:
        for action in line['actions']:
            if action['pattern'].id in PERIOD_PHRASES:
                return action['params']['a'], action['params']['b']
    raise AssertionError('o cenário fala do período, mas nenhuma linha dele define um')


@d.dado('que pedidos diferentes do período têm {a:quantidades}')
def soma_produtos(ctx, a):
    """Confere na planilha falsa as quantidades de cada produto nos pedidos do período que o cenário consulta."""
    orders = world.between(*_scenario_period(ctx))
    for name, units in a.items():
        found = sorted(q for row in orders for n, q in world.items(row) if n == name)
        ctx.check(f'{name} nos pedidos do período', sorted(units), found)


@d.dado('que um pedido com {a:itens} tem "{b:txt}" em Outro Espec.')
def outro_espec(ctx, a, b):
    """Confere na planilha falsa o pedido com esses produtos e esse Outro Espec."""
    found = [o for o in world.orders() if dict(world.items(o)) == a and o['outro espec.'] == b]
    ctx.check('Pedidos com esses produtos e Outro Espec.', 1, len(found))
    ctx.mem['orders'] = found


@d.dado('que um pedido tem {a:n} {x:palavra} e outro tem {b:n} {y:palavra}')
def maiusculas(ctx, a, x, b, y):
    """Confere na planilha falsa os dois pedidos do mesmo produto escrito com maiúsculas diferentes."""
    first = [o for o in world.orders() if (x, a) in world.items(o)]
    second = [o for o in world.orders() if (y, b) in world.items(o)]
    ctx.check(f'Pedidos com {a} {x}', 1, len(first))
    ctx.check(f'Pedidos com {b} {y}', 1, len(second))
    ctx.mem['orders'] = first + second
    ctx.mem['product'] = x


@d.entao('Produtos está no estado vazio')
def vazio(ctx):
    """Confere o estado vazio de Produtos."""
    ctx.check('Produtos vazio', True, 'products.empty_state' in ctx.app.ids())


@d.entao('os cards mostram {a:qpedidos}, {b:qitens} e {c:qprodutos}', alias=('vejo {a:qpedidos}, {b:qitens} e {c:qprodutos}',))
def cards_mostram(ctx, a, b, c):
    """Lê os três cards de Produtos."""
    got = cards(ctx.app)
    ctx.check('Pedidos', a, got['orders'])
    ctx.check('Itens a expedir', b, got['items'])
    ctx.check('SKUs únicos', c, got['products'])


@d.entao('a tabela mostra {l:itens}', alias=('vejo {l:itens}',))
def tabela(ctx, l):
    """Lê a tabela de resumo (produto e unidades): tem exatamente estas linhas."""
    ctx.check('Tabela de produtos', l, table_rows(ctx.app))


@d.entao('a tabela tem uma linha só, com {n:n}', alias=('vejo uma linha só, com {n:n}',))
def linha_unica(ctx, n):
    """A tabela tem uma única linha, com essa quantidade (e o produto do Dado, se ele o disse)."""
    rows = table_rows(ctx.app)
    ctx.check('Linhas da tabela', 1, len(rows))
    ctx.check('Unidades da linha', n, next(iter(rows.values()), None))
    if 'product' in ctx.mem:
        ctx.check('Produto da linha', ctx.mem['product'].casefold(), next(iter(rows), '').casefold())


@d.entao('o total geral é {n:n}')
def total(ctx, n):
    """A soma das linhas da tabela é o total, e bate com o card de itens."""
    ctx.check('Total geral', n, total_geral(ctx.app)['total'])


@d.entao('{dia:dia} mostra {a:qpedidos} e {b:qitens}')
def dia_mostra(ctx, dia, a, b):
    """Lê o título e o subtítulo do grupo do dia na aba Por Dia."""
    groups = day_groups(ctx.app)
    found = next((v for k, v in groups.items() if k.startswith(f'{dia}/')), (None, None))
    ctx.check(f'{dia}: pedidos', a, found[0])
    ctx.check(f'{dia}: itens', b, found[1])


@d.entao('vejo os pedidos {l:pedidos}, com tipo de entrega e telefone')
def pedidos_listados(ctx, l):
    """Aba Por Pedido: os pedidos, cada um com o tipo de entrega e o telefone da planilha."""
    groups = order_groups(ctx.app)
    ctx.check('Pedidos listados', l, list(groups))
    wanted = {n: [world.order(n)['modalidade'], world.order(n)['tel']] for n in l}
    ctx.check('Tipo de entrega e telefone de cada pedido', wanted, {n: [g['delivery'], g['phone']] for n, g in groups.items()})


@d.entao('o pedido de {dia:dia} fica de fora')
def dia_fora(ctx, dia):
    """Na aba Por Pedido estão os pedidos do período e nenhum do dia."""
    start, end = ctx.mem['period']
    open_tab(ctx.app, 'Por Pedido', TABS['Por Pedido'])
    shown = set(order_groups(ctx.app))
    of_day = {o['pedido'] for o in world.orders() if o['data'].startswith(f'{dia}/')}
    ctx.check(f'A planilha tem pedidos em {dia}', True, bool(of_day))  # a day with no order would be "left out" by any result
    ctx.check('Pedidos do período', sorted(o['pedido'] for o in world.between(start, end)), sorted(shown))
    ctx.check(f'Pedidos de {dia} no resultado', [], sorted(shown & of_day))


def _lines(block: str) -> list[str]:
    return sorted(line.strip() for line in block.splitlines() if line.strip())


def _units(totals: dict[str, int]) -> list[str]:
    return sorted(f'{units} -> {name}' for name, units in totals.items())


@d.entao('o texto copiado traz o período, os totais e os produtos')
def copiado(ctx):
    """O texto copiado tem as três seções do app (período, dias, pedidos), cada uma igual à da planilha, nada mais."""
    start, end = ctx.mem['period']
    text = ctx.mem['copied']
    sections = text.split('\n\n' + '-' * 55)
    ctx.check('Seções do texto copiado', 3, len(sections))
    if len(sections) != 3:
        return {'área de transferência': text}
    orders = world.between(start, end)
    head, *lines = [line.strip() for line in sections[0].strip().splitlines()] or ['']
    ctx.check('Período e pedidos do texto copiado', f'Entre {start} e {end} há {len(orders)} pedido(s)', head)
    ctx.check('Produtos do texto copiado', _units(world.totals(orders)), sorted(lines))
    days = {day: [o for o in orders if o['data'] == day] for day in {o['data'] for o in orders}}
    totals, details = sections[1].split('>> Dia '), sections[2].split('>> Dia ')
    ctx.check('Texto fora dos dias do texto copiado', ['', ''], [totals[0].strip(), details[0].strip()])
    ctx.check('Produtos de cada dia do texto copiado', sorted((f'{day} - {len(rows)} pedido(s)', _units(world.totals(rows))) for day, rows in days.items()),
              sorted((header.strip(), _lines(body)) for header, _, body in (block.partition('\n') for block in totals[1:])))
    wanted = sorted((f'{day} - {len(rows)} pedido(s)', sorted((f'{o["pedido"]} | {o["modalidade"]} | {o["tel"]}', sorted(f'{q} -> {n}' for n, q in world.order_products(o))) for o in rows)) for day, rows in days.items())
    seen = []
    for block in details[1:]:
        header, _, rest = block.partition('\n')
        before, *each = rest.split('Pedido: ')
        ctx.check(f'Texto fora dos pedidos de {header.strip()}', '', before.strip())
        seen.append((header.strip(), sorted((first.strip(), _lines(body)) for first, _, body in (one.partition('\n') for one in each))))
    ctx.check('Pedidos de cada dia do texto copiado', wanted, sorted(seen))
    return {'área de transferência': text}


@d.entao('o arquivo é criado com o mesmo texto do Copiar')
def salvo(ctx):
    """O arquivo existe e é igual ao que Copiar põe na área de transferência."""
    saved = SAVED.read_bytes().decode('utf-8-sig').replace('\r\n', '\n')
    ctx.check('Arquivo igual ao texto do Copiar', copied(ctx.app, 'products.copy'), saved)
    return {'arquivo': saved}


@d.entao('os itens somam {n:n} nos cards, na tabela e nas duas abas')
def itens_em_toda_parte(ctx, n):
    """Cards, total da tabela, soma de Por Dia e soma de Por Pedido são iguais ao número."""
    seen = ctx.mem['seen']
    by_day = sum(items for _, items in seen['Por Dia'].values())
    by_order = sum(sum(g['units'].values()) for g in seen['Por Pedido'].values())
    ctx.check('Itens: cards, tabela, Por Dia e Por Pedido', [n] * 4, [seen['summary']['cards']['items'], seen['summary']['table'], by_day, by_order])


@d.entao('os pedidos são {n:n} no card, em Por Dia e em Por Pedido')
def pedidos_em_toda_parte(ctx, n):
    """O card, a soma de Por Dia e a contagem de Por Pedido são iguais ao número."""
    seen = ctx.mem['seen']
    ctx.check('Pedidos: card, Por Dia e Por Pedido', [n] * 3,
              [seen['summary']['cards']['orders'], sum(orders for orders, _ in seen['Por Dia'].values()), len(seen['Por Pedido'])])
