import netmock
from regression_api import scenario
from screens import DATES
from screens_opening import consult_and_wait_for_the_error, error_and_empty_screen

BAR = 'Credenciais não configuradas'


@scenario(start='launch', changes_settings=True, environment=netmock.prepared(ready=BAR, certificate=''))
def test_opening_without_a_certificate(ctx):
    ctx.step(lambda a: None, DATES)  # Dado: the data folder holds no certificate (the app is launched on it before the first step)
    ctx.step(lambda a: consult_and_wait_for_the_error(a, 'Erro DS18'), dialog='Erro DS18')
    ctx.step(lambda a: {'bar_says_no_credentials': a.text_of('status_bar.text').strip() == BAR, 'status': a.text_of('status_bar.text')}, dialog='Erro DS18')
    ctx.step(lambda a: {'ds18_error_and_empty_screen': error_and_empty_screen(a, 'Erro DS18')['ok'], 'dialog': error_and_empty_screen(a, 'Erro DS18')['dialog']}, dialog='Erro DS18')
