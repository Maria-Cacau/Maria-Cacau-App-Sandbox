import netmock
import reading
from netmock import SIMULATION
from regression_api import scenario
from screens import wait_dialog
from screens_settings import SETTINGS_MASK, account_file, certificate_rows, not_a_certificate, open_settings, pick_certificate_file, select_certificate

ERROR = 'Dados inválidos. Confirme se o arquivo está correto e tente novamente.'


@scenario(start='launch', changes_settings=True, environment=netmock.prepared(ready='Credenciais', certificate=''))
def test_a_file_that_is_not_a_certificate_shows_an_error_and_keeps_the_previous(ctx):
    def valid_certificate_configured(app):
        open_settings(app)
        select_certificate(app, account_file('valid.json'))
        return {'certificate': ' '.join(certificate_rows(app))}

    ctx.step(valid_certificate_configured, mask_ids=SETTINGS_MASK)

    def pick_the_wrong_file(app):
        pick_certificate_file(app, not_a_certificate())
        wait_dialog(app, 'Dados inválidos')

    ctx.step(pick_the_wrong_file, dialog='Dados inválidos', mask_ids=SETTINGS_MASK)

    def error_message(app):
        texts = wait_dialog(app, 'Dados inválidos')
        return {'invalid_file_error': ERROR in texts, 'dialog': texts}

    ctx.step(error_message, dialog='Dados inválidos', mask_ids=SETTINGS_MASK)

    def previous_certificate_kept(app):
        stored = SIMULATION.stored()['certificate']  # what is really on disk, not the card the screen kept
        app.launch(SIMULATION.environment(), 'Planilha selecionada')
        open_settings(app)
        text = ' '.join(certificate_rows(app))
        return {'valid_certificate_still_configured': stored and 'Configurado' in text and reading.compact('valid.json') in reading.compact(text), 'certificate': text}

    ctx.step(previous_certificate_kept, mask_ids=SETTINGS_MASK)
