import netmock
from regression_api import scenario
from screens import DATES
from screens_opening import consult_and_wait_for_the_error, error_and_empty_screen

BAR = 'Nenhuma planilha selecionada'


@scenario(start='launch', changes_settings=True, environment=netmock.prepared(ready=BAR, sheets=(), active=''))
def test_opening_with_a_certificate_and_no_sheet(ctx):
    ctx.step(lambda a: None, DATES)  # Dado: the data folder holds a certificate and no sheet
    ctx.step(lambda a: consult_and_wait_for_the_error(a, 'Erro DS18'), dialog='Erro DS18')
    ctx.step(lambda a: {'bar_says_no_sheet': BAR in a.text_of('status_bar.text'), 'status': a.text_of('status_bar.text')}, dialog='Erro DS18')
    ctx.step(lambda a: {'ds18_error_and_empty_screen': error_and_empty_screen(a, 'Erro DS18')['ok'], 'dialog': error_and_empty_screen(a, 'Erro DS18')['dialog']}, dialog='Erro DS18')
