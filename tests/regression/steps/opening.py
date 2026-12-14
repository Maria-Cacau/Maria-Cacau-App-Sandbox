"""Abertura do app: o que a janela mostra logo que abre e o que acontece quando falta certificado ou planilha."""

from netmock import SHEET_ID, SIMULATION
from screens import status, wait_dialog

from . import DICTIONARY as d
from .worlds import world as simulated

NO_CERTIFICATE = 'Credenciais não configuradas'
NO_SHEET = 'Nenhuma planilha selecionada'


@d.dado('que existe uma credencial salva e uma planilha conectada', start='launch')
def padrao(ctx):
    """O app abre no ambiente de teste: credencial falsa e a Planilha de teste em uso."""
    _configured(ctx)


@d.dado('que não há certificado guardado', world=simulated(ready=NO_CERTIFICATE, certificate=''))
def sem_certificado(ctx):
    """Abre o app com a pasta de dados sem certificado."""
    ctx.check('Certificado guardado', False, SIMULATION.stored()['certificate'])
    ctx.check('Barra de status', NO_CERTIFICATE, status(ctx.app), NO_CERTIFICATE in status(ctx.app))


@d.dado('que há certificado guardado e nenhuma planilha', world=simulated(ready=NO_SHEET, sheets=(), active=''))
def sem_planilha(ctx):
    """Abre o app com certificado e sem planilha."""
    stored = SIMULATION.stored()
    ctx.check('Certificado guardado', True, stored['certificate'])
    ctx.check('Planilhas guardadas', [], stored['sheets'])


@d.dado('que o certificado guardado é ilegível', world=simulated(certificate='unreadable'))
def certificado_ilegivel(ctx):
    """Abre o app com um certificado cuja chave não carrega, e a Planilha de teste em uso."""
    stored = SIMULATION.stored()
    ctx.check('Certificado guardado', True, stored['certificate'])
    ctx.check('Planilha em uso guardada', SHEET_ID, stored['active'])


@d.quando('abro o app')
def abrir(ctx):
    """Espera a janela aberta e carregada (o app é aberto antes da primeira linha)."""
    ctx.check('Janela aberta', True, ctx.app.window.is_visible())


@d.entao('a janela aparece autenticada, com a planilha ativa')
def autenticada(ctx):
    """Lê a barra de status: credenciais configuradas e planilha selecionada."""
    _configured(ctx)


@d.entao('a janela abre e pode ser usada')
def janela_usavel(ctx):
    """A janela está visível e a barra lateral responde."""
    ctx.check('Janela aberta e utilizável', True, ctx.app.window.is_visible() and 'sidebar.item.products' in ctx.app.ids())


@d.entao('a consulta mostra o erro {e:cod} e a tela continua vazia', dialog=lambda p: f'Erro {p["e"]}')
def erro_vazio(ctx, e):
    """O diálogo de erro traz o código e Produtos segue no estado vazio."""
    texts = wait_dialog(ctx.app, f'Erro {e}')
    ctx.check(f'Diálogo com o erro {e}', True, any(f'Erro {e}' in t for t in texts))
    ctx.check('Produtos vazio', True, 'products.empty_state' in ctx.app.ids())


def _configured(ctx):
    bar = status(ctx.app)
    ctx.check('Credenciais configuradas', True, bar.startswith('Credenciais: configuradas'))
    ctx.check('Planilha selecionada', True, 'Planilha selecionada:' in bar)
