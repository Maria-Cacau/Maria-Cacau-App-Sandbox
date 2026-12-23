"""Meta: buscar um pedido, a situação que a tela dá, enviar para a Meta e o que a Meta recebe. Todos rodam no app em modo normal,
com Meta, Google e a planilha simulados; o que o pedido é vem da planilha falsa."""

from netmock import SIMULATION, today
from scenes.common import current_screen, wait_dialog
from scenes.meta import (
    can_send,
    note,
    notice,
    open_meta,
    search,
    send,
    send_label,
    short,
)
from scenes.meta_world import meta_posts, settle_posts

from . import DICTIONARY as d
from . import world
from .common import BUTTONS
from .worlds import META

FAILED = 'Não foi possível enviar'
READY = 'Pronto para enviar'
MOTIVES = {'down': 'Não foi possível falar com a Meta. Tente novamente em instantes.', 'refuse': 'A Meta recusou o envio deste pedido.'}  # what the screen says per answer of the simulated Meta


def given(template: str, **options):
    return d.dado(template, world=META, start='launch', **options)


def when(template: str, **options):
    return d.quando(template, world=META, **options)


def then(template: str, **options):
    return d.entao(template, world=META, **options)


def _open(ctx, number: str) -> None:
    open_meta(ctx.app)
    ctx.mem['order'] = number


def _seen(app) -> dict:
    return {'notice': notice(app), 'can': can_send(app), 'hidden': send_label(app) is None}


def _search(ctx, number: str) -> None:
    app = ctx.app
    if current_screen(app) != 'meta':
        open_meta(app)
    search(app, number)
    ctx.mem['order'] = number
    ctx.mem.setdefault('seen', {})[number] = _seen(app)
    ctx.snap(number)


def _send(ctx, double: bool = False) -> None:
    send(ctx.app, double)
    ctx.mem['envio'] = {'notice': notice(ctx.app), 'note': note(ctx.app)}
    ctx.snap('envio')


BUTTONS[('meta', 'enviar')] = _send


def _situation(ctx, number) -> tuple[dict, str]:
    """What the screen says about an order: read now when it is the one on the screen, as it was when it was searched otherwise."""
    if number in (None, ctx.mem['order']):
        return _seen(ctx.app), ctx.mem['order']
    return ctx.mem['seen'][number], number


def _state(ctx, seen: dict, wanted: str) -> None:
    state = 'ativo' if seen['can'] else 'oculto' if seen['hidden'] else 'desativado'
    ctx.check('Enviar', wanted, state)


def _row_fields(row: dict) -> dict:
    return {'telefone': bool(row['tel']), 'e-mail': bool(row['email']), 'nome': bool(row['nome comprador']), 'CEP': bool(row['cep']), 'cidade': bool(row['cidade'])}


@given('que o pedido {p:pedido} foi pago hoje e tem telefone, e-mail, nome, CEP e cidade')
def pago_completo(ctx, p):
    """Confere na planilha falsa o pedido pago hoje e completo; abre Meta."""
    _open(ctx, p)
    row = world.order(p)
    ctx.check(f'Pedido {p} pago há (dias)', 0, world.paid_days_ago(row))
    ctx.check(f'Dados do pedido {p} na planilha', {k: True for k in _row_fields(row)}, _row_fields(row))


@given('que o pedido {p:pedido} foi enviado em {dia:data}')
def enviado_em(ctx, p, dia):
    """Confere na planilha falsa a data em que o pedido foi enviado; abre Meta."""
    _open(ctx, p)
    ctx.check(f'Pedido {p} enviado em', dia, world.order(p)['meta dt envio'])


@given('que o pedido {p:pedido} foi pago há {n:n} dias e o {q:pedido} há {m:n} dias')
def pago_ha_dias(ctx, p, n, q, m):
    """Confere na planilha falsa há quantos dias cada pedido foi pago (as datas se mexem com o dia de hoje); abre Meta."""
    _open(ctx, p)
    ctx.check(f'Pedido {p} pago há (dias)', n, world.paid_days_ago(world.order(p)))
    ctx.check(f'Pedido {q} pago há (dias)', m, world.paid_days_ago(world.order(q)))


@given('que o pedido {p:pedido} ainda não tem data do 1º pagamento')
def sem_primeiro_pagamento(ctx, p):
    """Confere na planilha falsa que o pedido não tem data do 1º pagamento; abre Meta."""
    _open(ctx, p)
    ctx.check(f'Pedido {p} data do 1º pagamento', '', world.order(p)['data 1ªpgto'])


@given('que o pedido {a:pedido} não tem telefone nem e-mail, o {b:pedido} só tem telefone e o {c:pedido} só tem e-mail')
def contatos(ctx, a, b, c):
    """Confere na planilha falsa o telefone e o e-mail de cada um dos três pedidos; abre Meta."""
    _open(ctx, c)
    ctx.mem['orders'] = [a, b, c]
    found = {n: [bool(world.order(n)['tel']), bool(world.order(n)['email'])] for n in (a, b, c)}
    ctx.check('Telefone e e-mail de cada pedido na planilha', {a: [False, False], b: [True, False], c: [False, True]}, found)


@given('que busquei o pedido {p:pedido}, pronto para enviar')
def buscado_pronto(ctx, p):
    """Abre Meta, busca o pedido e confere que a situação é "Pronto para enviar"."""
    _search(ctx, p)
    ctx.check('Situação', READY, ctx.mem['seen'][p]['notice'])


@given('que busquei o pedido {p:pedido} e a Meta {m:meta}')
def buscado_meta(ctx, p, m):
    """Busca o pedido e faz a Meta simulada cair ou recusar daqui em diante."""
    _search(ctx, p)
    SIMULATION.control(meta=m)
    ctx.mem['meta'] = m
    ctx.check('Situação', READY, ctx.mem['seen'][p]['notice'])


@given('que o pedido {p:pedido} tem valor total zerado')
def valor_zerado(ctx, p):
    """Confere na planilha falsa o total do pedido; abre Meta."""
    _open(ctx, p)
    ctx.check(f'Pedido {p} valor total', '0,00', world.order(p)['total'])


@given('que o pedido {p:pedido} está na tela e a conexão com a planilha caiu')
def planilha_caiu(ctx, p):
    """Busca o pedido, confere que ele está na tela e derruba a planilha simulada."""
    _search(ctx, p)
    SIMULATION.control(sheets='drop')
    ctx.check('Situação', READY, ctx.mem['seen'][p]['notice'])


@given('que o pedido {p:pedido} está pago e só tem telefone e primeiro nome')
def dados_incompletos(ctx, p):
    """Confere na planilha falsa o pedido pago, com telefone, sem e-mail e só o primeiro nome; abre Meta."""
    _open(ctx, p)
    row = world.order(p)
    wanted = {'pago': True, 'telefone': True, 'e-mail': False, 'só o primeiro nome': True}
    ctx.check(f'Dados do pedido {p} na planilha', wanted,
              {'pago': row['data 1ªpgto'] != '', 'telefone': bool(row['tel']), 'e-mail': bool(row['email']), 'só o primeiro nome': len(row['nome comprador'].split()) == 1})


@when('busco o pedido {p:pedido}', alias=('busco o pedido', 'busco o {p:pedido}'))
def buscar(ctx, p=None):
    """Digita o número no campo da tela Meta e busca (sem número, o pedido do Dado)."""
    _search(ctx, p or ctx.mem['order'])


def _search_all(ctx, numbers: list[str]) -> None:
    last = ctx.more
    for position, number in enumerate(numbers):
        ctx.more = last or position < len(numbers) - 1
        _search(ctx, number)
    ctx.more = last


@when('busco os pedidos {l:pedidos}, um por vez', alias=('busco os três, um por vez',))
def buscar_varios(ctx, l=None):
    """Busca cada pedido em sequência (sem lista, os três pedidos do Dado)."""
    _search_all(ctx, l or ctx.mem['orders'])


@when('busco o {a:pedido} e depois o {b:pedido}')
def buscar_dois(ctx, a, b):
    """Busca um pedido e depois o outro; a tela do primeiro fica numa imagem extra se uma linha adiante a lê."""
    _search_all(ctx, [a, b])


@when('busco o pedido de novo')
def buscar_de_novo(ctx):
    """Busca outra vez o último pedido."""
    _search(ctx, ctx.mem['order'])


@when('clico duas vezes seguidas em Enviar')
def enviar_duplo(ctx):
    """Dá dois cliques rápidos no botão Enviar."""
    _send(ctx, double=True)


@then('a situação mostra "{t:txt}"[ com {detalhe:detalhe}][,][ e [o botão ]Enviar {s:estado}]',
      alias=('o {p:pedido} mostra "{t:txt}"[ com {detalhe:detalhe}][,][ e [o botão ]Enviar {s:estado}]', 'o {p:pedido} está "{t:txt}"[ e Enviar {s:estado}]'))
def situacao(ctx, t, detalhe=None, s=None, p=None):
    """Lê a situação do pedido na tela (ou a que ele tinha quando foi buscado) e o estado do botão Enviar."""
    seen, number = _situation(ctx, p)
    wanted = t
    if detalhe == 'hoje':
        wanted = f'{t} em {short(today())}'
    if detalhe == 'prazo':
        wanted = f'{t} — pagamento em {short(world.day(world.order(number)["data 1ªpgto"]))}, limite de 7 dias'
    ctx.check('Situação', wanted, seen['notice'])
    if s:
        _state(ctx, seen, s)
    if p:
        ctx.claim(p, p.split(',')[0])


@then('a situação mostra a data do envio[ e [o botão ]Enviar {s:estado}]')
def situacao_data(ctx, s=None):
    """A situação é "Enviado para a Meta" com a data de hoje."""
    seen = _seen(ctx.app)
    ctx.check('Situação', f'Enviado para a Meta em {short(today())}', seen['notice'])
    if s:
        _state(ctx, seen, s)


@then('{l:pedidos} podem ser enviados')
def podem_enviar(ctx, l):
    """Cada pedido tinha Enviar ativo quando foi buscado."""
    ctx.check('Enviar ativo em cada pedido', [True] * len(l), [ctx.mem['seen'][n]['can'] for n in l])
    for number in l:
        ctx.claim(number, number.split(',')[0])


@then('a Meta recebe um envio[ só com os dados que existem]', alias=('a Meta recebe o pedido uma vez só', 'a Meta recebe o pedido uma vez, só com os dados que existem'))
def recebe(ctx):
    """O simulador da Meta recebeu um único evento de compra, deste pedido, só com os campos que a planilha tem."""
    posts = settle_posts(ctx.app, 1)
    number = ctx.mem['order']
    ctx.check('Envios recebidos pela Meta', 1, len(posts))
    first = posts[0] if posts else {}
    ctx.check('Pedido recebido pela Meta', number.replace(',', '-'), first.get('order'))
    ctx.check('Evento da Meta', 'Purchase', first.get('event_name'))
    ctx.check('Campos enviados à Meta', world.meta_keys(world.order(number)), first.get('user_data'))


@then('o envio mostra "Não foi possível enviar" com o motivo', alias=('a situação mostra "Não foi possível enviar" com o motivo',))
def falha_com_motivo(ctx):
    """O envio falhou e a tela diz o motivo da resposta que a Meta simulada deu."""
    envio = ctx.mem['envio']
    ctx.check('Situação do envio', FAILED, envio['notice'])
    ctx.check('Motivo', MOTIVES[ctx.mem['meta']], envio['note'])
    ctx.claim('envio', 'falha')


@then('o envio mostra "{t:txt}" e nada vai para a Meta')
def recusado_sem_envio(ctx, t):
    """O envio falhou com este motivo e a Meta não recebeu nada."""
    envio = ctx.mem['envio']
    ctx.check('Situação do envio', FAILED, envio['notice'])
    ctx.check('Motivo', t, envio['note'], t.rstrip('.') == (envio['note'] or '').rstrip('.'))  # the screen ends the reason with a period
    ctx.check('Envios recebidos pela Meta', [], meta_posts())


@then('na nova busca a situação mostra "{t:txt}" e Enviar {s:estado}', alias=('na nova busca o pedido está "{t:txt}" e Enviar {s:estado}',))
def nova_busca(ctx, t, s):
    """Lê a situação da busca que acabou de ser feita e o botão Enviar."""
    seen = _seen(ctx.app)
    ctx.check('Situação', t, seen['notice'])
    _state(ctx, seen, s)


@then('a busca mostra o pedido com Enviar {s:estado}')
def busca_com_enviar(ctx, s):
    """O botão Enviar estava assim quando o pedido foi buscado."""
    number = ctx.mem['order']
    _state(ctx, ctx.mem['seen'][number], s)
    ctx.claim(number, 'busca')


@then('aparece o diálogo "{t:txt}" e a tela volta a ficar vazia, sem poder enviar o pedido anterior', dialog=lambda p: p['t'])
def dialogo_e_tela_vazia(ctx, t):
    """Abre o diálogo de erro, a tela da Meta fica vazia e o Enviar não pode ser usado."""
    texts = wait_dialog(ctx.app, t)
    ctx.check('Diálogo', t, t if t in texts else texts)
    ctx.check('Tela da Meta vazia', True, 'meta.empty_state' in ctx.app.ids())
    ctx.check('Enviar sem poder usar', False, can_send(ctx.app))
