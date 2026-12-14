"""Entregas: consultar um dia, os cards, o gráfico por tipo de entrega, a tabela de pendências e o texto copiado."""

from screens_deliveries import DATE, NO_PENDING, cards, chart, consult, copy_report, open_deliveries, pending_rows, query_day

from . import DICTIONARY as d
from . import world
from .common import BUTTONS


def deliveries_empty(app) -> None:
    """Entregas open with no result."""
    from screens_deliveries import EMPTY
    open_deliveries(app)
    if EMPTY not in app.ids():
        app.click('deliveries.clear')
        if not app.until(lambda: EMPTY in app.ids(), 15):
            raise RuntimeError('Limpar did not bring back the empty state of Entregas')


d.states['deliveries-empty'] = deliveries_empty


def money(text: str) -> float:
    return float(text.replace('R$ ', '').replace('.', '').replace(',', '.'))


def _day(ctx, day: str, shown: str) -> None:
    ctx.check('Data consultada', day, shown)
    ctx.mem['day'] = day


@d.dado('que consultei Entregas em {dia:data}', alias=('que consultei {dia:data}',), start='deliveries-empty')
def consultado(ctx, dia):
    """Abre Entregas, escolhe o dia e consulta."""
    open_deliveries(ctx.app)
    _day(ctx, dia, query_day(ctx.app, dia))


@d.dado('que escolhi {dia:data} em Entregas', alias=('que escolhi {dia:data}',), start='deliveries-empty')
def escolhido(ctx, dia):
    """Abre Entregas e escolhe o dia, sem consultar."""
    open_deliveries(ctx.app)
    _day(ctx, dia, ctx.app.set_date(DATE, dia))


@d.quando('consulto Entregas em {dia:data}', alias=('consulto {dia:data}',), start='deliveries-empty')
def consultar(ctx, dia):
    """Escolhe o dia e consulta."""
    _day(ctx, dia, query_day(ctx.app, dia))


BUTTONS[('deliveries', 'consultar')] = lambda ctx: consult(ctx.app)
BUTTONS[('deliveries', 'copiar')] = lambda ctx: ctx.mem.update(copied=copy_report(ctx.app))


@d.dado('que {dia:data} tem {a:tipos}')
def entregas_por_tipo(ctx, dia, a):
    """Confere na planilha falsa quantos pedidos do dia há de cada tipo de entrega."""
    found: dict[str, int] = {}
    for row in world.between(dia, dia):
        found[row['modalidade']] = found.get(row['modalidade'], 0) + 1
    ctx.check(f'Pedidos de {dia} por tipo na planilha', a, found)


@d.dado('que em {dia:data} faltam {a:valor}, {b:valor}, {c:valor} e um pagou {e:valor} a mais')
def faltam_valores(ctx, dia, a, b, c, e):
    """Confere na planilha falsa que o dia tem pedidos com estes valores a pagar, um deles pago a mais."""
    found = [world.to_pay(r) for r in world.between(dia, dia)]
    missing = []
    for value in (money(a), money(b), money(c), -money(e)):
        if value in found:
            found.remove(value)
        else:
            missing.append(value)
    ctx.check(f'O que falta pagar em {dia}, como a planilha diz', [], missing)


@d.dado('que o pedido {p:pedido} tem {v:valor} a pagar')
def pedido_deve(ctx, p, v):
    """Confere na planilha falsa o valor a pagar do pedido."""
    ctx.check(f'Pedido {p} a pagar na planilha', money(v), world.to_pay(world.order(p)))


@d.dado('que em {dia:data} há {n:n} pedidos, {m:n} deles pendente')
def dia_pendente(ctx, dia, n, m):
    """Confere na planilha falsa os pedidos do dia e quantos estão pendentes."""
    rows = world.between(dia, dia)
    ctx.check(f'Pedidos de {dia} na planilha', [n, m], [len(rows), len([r for r in rows if world.to_pay(r) > 0])])


@d.dado('que em {dia:data} tudo está pago')
def dia_pago(ctx, dia):
    """Confere na planilha falsa que nada está a pagar no dia."""
    rows = world.between(dia, dia)
    ctx.check(f'Pedidos de {dia} na planilha', True, bool(rows) and all(world.to_pay(r) <= 0 for r in rows))


@d.entao('o gráfico mostra {l:itens}')
def grafico(ctx, l):
    """Lê as barras do gráfico de entregas por tipo (lidas por OCR)."""
    ctx.check('Gráfico por tipo de entrega', l, chart(ctx.app))


@d.entao('o total de entregas é {n:n}')
def total(ctx, n):
    """Lê o card de total de entregas."""
    ctx.check('Total de entregas', n, cards(ctx.app)['total'])


@d.entao('os pagamentos pendentes são {n:n}')
def pendentes(ctx, n):
    """Lê o card de pagamentos pendentes."""
    ctx.check('Pagamentos pendentes', n, cards(ctx.app)['pending'])


@d.entao('vejo {n:n} entregas, uma de {a:nome} e uma de {b:nome}')
def dois_tipos(ctx, n, a, b):
    """O card de total e o gráfico têm uma entrega de cada tipo."""
    ctx.check('Total de entregas', n, cards(ctx.app)['total'])
    ctx.check('Gráfico por tipo de entrega', {a: 1, b: 1}, chart(ctx.app))


@d.entao('vejo {n:n} pendências: a de {v:valores}')
def pendencias_valores(ctx, n, v):
    """O card de pendências e a coluna de valor da tabela."""
    ctx.check('Pagamentos pendentes', n, cards(ctx.app)['pending'])
    ctx.check('Valores da tabela de pendências', v, [r['value'] for r in pending_rows(ctx.app)])


@d.entao('vejo {p:pedido}, {c:nome}, {e:nome}, {t:tel} e {v:valor}')
def pendencia_linha(ctx, p, c, e, t, v):
    """A tabela de pendências tem uma linha só, com pedido, cliente, entrega (lida do selo por OCR), telefone e valor."""
    ctx.check('Linha da tabela de pendências', [{'order': p, 'name': c, 'carrier': e, 'phone': t, 'value': v}], pending_rows(ctx.app, carrier=True))


@d.entao('vejo "{t:txt}" no lugar da tabela')
def sem_pendencia(ctx, t):
    """A mensagem aparece e a tabela de pendências não existe."""
    ids = ctx.app.ids()
    ctx.check('Mensagem no lugar da tabela', t, ctx.app.text_of(NO_PENDING) if NO_PENDING in ids else None)
    ctx.check('Tabela de pendências ausente', True, 'deliveries.table' not in ids)


@d.entao('a soma do gráfico é igual ao total de entregas')
def soma_grafico(ctx):
    """A soma das barras do gráfico é o card de total."""
    ctx.check('Soma do gráfico = total de entregas', cards(ctx.app)['total'], sum(chart(ctx.app).values()))


@d.entao('os pendentes do card são as linhas da tabela')
def cards_tabela(ctx):
    """O card de pendências é o número de linhas da tabela."""
    ctx.check('Pendentes do card = linhas da tabela', cards(ctx.app)['pending'], len(pending_rows(ctx.app)))


@d.entao('os tipos do card são as barras do gráfico')
def cards_barras(ctx):
    """O card de tipos de entrega é o número de barras do gráfico."""
    ctx.check('Tipos do card = barras do gráfico', cards(ctx.app)['carriers'], len(chart(ctx.app)))


@d.entao('o texto traz o dia, a quantidade por tipo e a pendência com o telefone')
def copiado(ctx):
    """O texto copiado tem o dia, a quantidade por tipo e cada pendência com o telefone, como a planilha diz."""
    day = ctx.mem['day']
    rows = world.between(day, day)
    kinds: dict[str, int] = {}
    for row in rows:
        kinds[row['modalidade']] = kinds.get(row['modalidade'], 0) + 1
    wanted = [f'Para o dia {day[:6]}{day[8:]} temos: {len(rows)} pedido(s)'] + [f'{k} = {n}' for k, n in kinds.items()]
    wanted += [f'{r["pedido"]} -> {r["nome comprador"]} | {r["modalidade"]} | {r["tel"]}' for r in rows if world.to_pay(r) > 0]
    text = ctx.mem['copied']
    ctx.check('Texto copiado com dia, tipos e pendência', wanted, [w for w in wanted if w in text])
    return {'área de transferência': text}
