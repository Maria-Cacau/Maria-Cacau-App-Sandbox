"""Configurações: o certificado, as planilhas salvas e a que está em uso, e o que o app guarda ao fechar. Todos rodam no app em modo
normal, com a pasta de dados preparada pelo mundo da frase e Google e a planilha simulados."""

import json
import time

from netmock import OTHER_ID, OTHER_NAME, SHEET_ID, SHEET_NAME, SIMULATION
from scenes import reading
from scenes.common import open_products, query, set_period, wait_dialog
from scenes.settings import (account_file, certificate_rows, close_the_window,
                             connect, fill_form, link, not_a_certificate,
                             open_form, open_settings, pick_certificate_file,
                             remove, rows, select_certificate, settings_state,
                             status, use)

from . import DICTIONARY as d
from . import world
from .worlds import SHEETS, sheets
from .worlds import world as simulated

NOTHING_STORED = {'certificate': False, 'sheets': [], 'active': ''}
FIRST_SETUP = simulated(ready='Credenciais', certificate='', sheets=(), active='')
CERTIFICATE_FILE = 'cert.json'


def _names(app, in_use: bool | None = None) -> list[str]:
    return [r['name'] for r in rows(app) if in_use is None or r['in_use'] == in_use]


def _field_error(app, field: str) -> str | None:
    shown = f'settings.{field}.error'
    return app.text_of(shown) if shown in app.ids() else None


def _card(app) -> str:
    return ' '.join(certificate_rows(app))


def _shows_file(card: str, name: str) -> bool:
    """The card ends with the "Arquivo" row (the app adds it last) and that row is the whole name, with the tolerance of `compact`
    for what OCR splits or drops: a shortened name, or one with more before it, is another file."""
    return reading.compact(card).endswith(reading.compact('Arquivo') + reading.compact(name))


@d.dado('que a planilha "{a:txt}" está em uso e a planilha "{b:txt}" está salva',
        alias=('que a loja tem "{a:txt}" em uso e "{b:txt}" salva', 'que "{a:txt}" está em uso e "{b:txt}" também está salva'),
        start='launch', world=lambda p: sheets(p['a'], p['b'], active=p['a']))
def duas_planilhas(ctx, a, b):
    """Abre Configurações com estas duas planilhas salvas, a primeira em uso (a pasta de dados já vem assim)."""
    open_settings(ctx.app)
    ctx.check('Planilha em uso', [a], _names(ctx.app, True))
    ctx.check('Planilhas salvas', sorted([a, b]), sorted(_names(ctx.app)))
    ctx.check('Planilha em uso guardada no disco', SHEETS[a], SIMULATION.stored()['active'])
    ctx.mem['sheet'] = a


@d.dado('que a planilha "{a:txt}" está em uso', alias=('que a "{a:txt}" está em uso',), start='launch', world=lambda p: sheets(p['a'], active=p['a']))
def uma_planilha(ctx, a):
    """Abre Configurações com só esta planilha salva, em uso (a pasta de dados já vem assim)."""
    open_settings(ctx.app)
    ctx.check('Planilhas e a em uso', [[a, True]], [[r['name'], r['in_use']] for r in rows(ctx.app)])
    ctx.mem['sheet'] = a


@d.dado('que a loja tem o certificado, duas planilhas salvas e a "{a:txt}" em uso', start='launch', world=FIRST_SETUP)
def tudo_configurado(ctx, a):
    """Configura pela tela, a partir de um app vazio, o certificado e as duas planilhas, deixa uma em uso e guarda o estado para comparar."""
    app = ctx.app
    open_settings(app)
    select_certificate(app, account_file('valid.json'))
    connect(app, SHEET_ID, SHEET_NAME)
    connect(app, OTHER_ID, OTHER_NAME)
    use(app, a)
    ctx.mem['before'] = state = settings_state(app)
    ctx.check('Certificado Configurado, com o arquivo', True, 'Configurado' in state['certificate'] and _shows_file(state['certificate'], 'valid.json'))
    ctx.check('Planilhas salvas e a em uso', [[n, i, n == a] for n, i in SHEETS.items()], [list(s) for s in state['sheets']])


@d.dado('que abri o formulário de conectar', start='launch', world=simulated(ready='Planilha selecionada'))
def formulario_aberto(ctx):
    """Abre Configurações e o formulário de conectar uma planilha, e guarda o que há salvo para comparar depois."""
    open_settings(ctx.app)
    open_form(ctx.app)
    ctx.app.blur()  # the link field has the focus and its caret blinks: the image would differ by a few pixels at random
    ctx.mem['before'] = {'rows': [[r['name'], r['in_use']] for r in rows(ctx.app)], 'stored': SIMULATION.stored()}
    ctx.check('Formulário aberto', True, 'settings.link.field' in ctx.app.ids())


@d.dado('que o app está sem certificado e sem planilha', start='launch', world=FIRST_SETUP)
def sem_nada(ctx):
    """Abre Configurações num app sem certificado e sem planilha."""
    open_settings(ctx.app)
    ctx.check('Guardado no disco', NOTHING_STORED, SIMULATION.stored())
    ctx.check('Barra de status', 'Credenciais não configuradas', status(ctx.app))


@d.dado('que o certificado "{f:txt}" está configurado', start='launch', world=simulated(ready='Credenciais', certificate=''))
def certificado_configurado(ctx, f):
    """Abre Configurações e seleciona o certificado válido pela tela."""
    open_settings(ctx.app)
    select_certificate(ctx.app, account_file(f))
    text = _card(ctx.app)
    ctx.check('Certificado Configurado', True, 'Configurado' in text)
    ctx.check('Arquivo do certificado', True, _shows_file(text, f))


@d.quando('seleciono o arquivo do certificado da loja')
def selecionar_certificado(ctx):
    """Escolhe, no diálogo do Windows, o arquivo do certificado da conta de serviço."""
    select_certificate(ctx.app, account_file(CERTIFICATE_FILE))
    ctx.mem['certificate_file'] = CERTIFICATE_FILE


@d.quando('seleciono um arquivo que não é um certificado')
def selecionar_invalido(ctx):
    """Escolhe um arquivo de texto qualquer e espera o diálogo de erro."""
    pick_certificate_file(ctx.app, not_a_certificate())
    wait_dialog(ctx.app, 'Dados inválidos')


@d.quando('conecto a planilha "{n:txt}"[ com o link dela]')
def conectar(ctx, n):
    """Abre o formulário, cola o link da planilha e o nome, e salva."""
    connect(ctx.app, SHEETS[n], n)
    ctx.mem['sheet'], ctx.mem['sheet_id'] = n, SHEETS[n]


@d.quando('clico em Usar na "{n:txt}"')
def usar(ctx, n):
    """Clica no botão Usar da linha e dá um tempo para uma mudança indevida aparecer."""
    use(ctx.app, n)
    time.sleep(2)
    ctx.mem['sheet'] = n


@d.quando('removo a planilha "{n:txt}" e confirmo', alias=('removo "{n:txt}" e confirmo',))
def remover(ctx, n):
    """Clica em Remover na linha e confirma o diálogo."""
    remove(ctx.app, n)


@d.quando('fecho e abro o app')
def fechar_e_abrir(ctx):
    """Fecha a janela como uma pessoa faz e abre o app de novo, na mesma pasta de dados."""
    close_the_window(ctx.app)
    ctx.app.launch(SIMULATION.environment(), 'Planilha selecionada')


@d.quando('salvo com o texto "{t:txt}" no lugar do link')
def salvar_link_ruim(ctx, t):
    """Preenche o formulário com este texto no lugar do link, salva e guarda o erro que o campo do link mostrou."""
    fill_form(ctx.app, t, OTHER_NAME)
    ctx.app.click('settings.connect_save')
    ctx.app.until(lambda: _field_error(ctx.app, 'link'), 10)
    ctx.mem['errors'] = {'link': _field_error(ctx.app, 'link')}


@d.quando('salvo com um link válido e o nome vazio', alias=('depois salvo com um link válido e o nome vazio',))
def salvar_nome_vazio(ctx):
    """Preenche o formulário com um link válido e o nome vazio, salva e guarda os erros dos campos."""
    fill_form(ctx.app, link(OTHER_ID), '')
    ctx.app.click('settings.connect_save')
    ctx.app.until(lambda: _field_error(ctx.app, 'name'), 10)
    ctx.mem['errors'] |= {'name': _field_error(ctx.app, 'name'), 'link_after': _field_error(ctx.app, 'link')}


@d.entao('o certificado aparece como Configurado, com a conta e o nome do arquivo')
def certificado_com_conta(ctx):
    """O cartão do certificado diz Configurado, a conta de serviço e o arquivo escolhido."""
    text, account = _card(ctx.app), json.loads(SIMULATION.account)['client_email']
    ctx.check('Certificado Configurado', True, 'Configurado' in text)
    ctx.check('Conta do certificado', account, account if account in text else text)
    ctx.check('Arquivo do certificado', True, _shows_file(text, ctx.mem['certificate_file']))


@d.entao('"{n:txt}" está em uso na tabela e na barra de status', alias=('"{n:txt}" fica em uso e a barra de status mostra o nome dela',))
def em_uso_tabela_e_barra(ctx, n):
    """Só esta planilha está marcada em uso na tabela e a barra de status traz o nome dela."""
    ctx.check('Planilha em uso na tabela', [n], _names(ctx.app, True))
    ctx.check('Barra de status', f'Planilha selecionada: {n}', status(ctx.app), f'Planilha selecionada: {n}' in status(ctx.app))


@d.entao('a consulta de Produtos funciona e traz pedidos')
def consulta_funciona(ctx):
    """Consulta a semana de pedidos falsos e confere que o app foi buscá-los na planilha conectada, assinando com o certificado."""
    app, before = ctx.app, len(SIMULATION.flows())
    open_products(app)
    set_period(app, *world.WEEK)
    query(app)
    used = SIMULATION.flows()[before:]
    paths = [f['path'] for f in used if f['host'] == 'sheets.googleapis.com']
    ctx.check('Pedidos na consulta', True, int(app.text_of('products.stat_orders.value')) > 0)
    ctx.check('Pedidos buscados na planilha conectada', True, bool(paths) and all(ctx.mem['sheet_id'] in p for p in paths))
    ctx.check('Pedido assinado pelo certificado', True, any(f.get('jwt_signature_verified') for f in SIMULATION.flows('oauth2.googleapis.com')))


@d.entao('só a planilha "{n:txt}" fica em uso, com o botão Usar desativado', alias=('só ela fica marcada como "Em uso", com o botão Usar desativado',))
def so_em_uso(ctx, n=None):
    """Só esta planilha está em uso (na tabela e no disco), com o Usar desativado e o das outras ativo (sem nome, a última planilha citada)."""
    n = n or ctx.mem['sheet']
    table = {r['name']: r for r in rows(ctx.app)}
    ctx.check('Planilha em uso', [n], _names(ctx.app, True))
    ctx.check('Botão Usar desta planilha', False, table[n]['can_use'])
    ctx.check('Botão Usar das outras', [True] * (len(table) - 1), [r['can_use'] for name, r in table.items() if name != n])
    ctx.check('Planilha em uso guardada no disco', SHEETS[n], SIMULATION.stored()['active'])


@d.entao('só a "{n:txt}" fica na tabela, sem marca de em uso')
def so_na_tabela(ctx, n):
    """A tabela tem só esta planilha, sem a marca de em uso."""
    ctx.check('Tabela de planilhas', [[n, False]], [[r['name'], r['in_use']] for r in rows(ctx.app)])


@d.entao('o certificado, as duas planilhas e a "{n:txt}" em uso continuam iguais')
def continuam_iguais(ctx, n):
    """Depois de fechar e abrir, o certificado, as planilhas e a que está em uso são os de antes."""
    after = settings_state(ctx.app)
    ctx.check('Planilha em uso', [n], [s[0] for s in after['sheets'] if s[2]])
    ctx.check('Certificado, planilhas e a em uso iguais', ctx.mem['before'], after)


@d.entao('o formulário de conectar fecha')
def formulario_fecha(ctx):
    """O formulário de conectar não está mais na tela."""
    ctx.check('Formulário de conectar fechado', True, 'settings.connect_form' not in ctx.app.ids())


@d.entao('o erro aparece no campo do link e depois no campo do nome')
def erros_nos_campos(ctx):
    """Cada envio mostrou o erro do seu campo, e o do link saiu quando o do nome apareceu."""
    errors = ctx.mem['errors']
    ctx.check('Erro no campo do link', True, bool(errors['link']))
    ctx.check('Erro no campo do nome', True, bool(errors['name']))
    ctx.check('Erro do link some quando o do nome aparece', None, errors['link_after'])


@d.entao('o formulário continua aberto e nada é salvo')
def formulario_aberto_nada_salvo(ctx):
    """O formulário segue aberto, a tabela é a de antes e o que o app guardou no disco não mudou."""
    before = ctx.mem['before']
    ctx.check('Formulário aberto', True, 'settings.connect_form' in ctx.app.ids())
    ctx.check('Tabela de planilhas', before['rows'], [[r['name'], r['in_use']] for r in rows(ctx.app)])
    ctx.check('Guardado no disco', before['stored'], SIMULATION.stored())


@d.entao('aparece o erro "{t:txt}"', dialog=lambda p: p['t'])
def erro_no_dialogo(ctx, t):
    """O diálogo de erro traz este texto."""
    texts = wait_dialog(ctx.app, t)
    ctx.check('Mensagem do erro', t, t if t in texts else texts)


@d.entao('o certificado "{f:txt}" continua configurado')
def certificado_continua(ctx, f):
    """O certificado está guardado no disco e, com o app aberto de novo, o cartão ainda o mostra Configurado."""
    ctx.check('Certificado guardado no disco', True, SIMULATION.stored()['certificate'])
    ctx.app.launch(SIMULATION.environment(), 'Planilha selecionada')
    open_settings(ctx.app)
    text = _card(ctx.app)
    ctx.check('Certificado Configurado', True, 'Configurado' in text)
    ctx.check('Arquivo do certificado', True, _shows_file(text, f))
