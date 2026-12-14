from regression_api import scenario
from screens_meta import can_send, notice, open_meta, search
from screens_meta_world import ORDER, WORLD


@scenario(start='launch', changes_settings=True, environment=WORLD)
def test_a_phone_or_an_email_is_needed(ctx):
    ctx.step(open_meta)
    seen = {}

    def search_the_three(app):
        for number in ('91006,0', '91007,0', '91008,0'):
            search(app, number)
            seen[number] = (notice(app), can_send(app))
            ctx.photo(number.split(',')[0], ORDER)

    ctx.step(search_the_three, mask_ids=ORDER)
    ctx.step(lambda a: {'no_contact_and_send_disabled': seen['91006,0'] == ('Sem telefone e sem e-mail — não é possível enviar', False), 'seen': seen['91006,0']}, mask_ids=ORDER)
    ctx.step(lambda a: {'phone_only_and_email_only_can_be_sent': seen['91007,0'][1] and seen['91008,0'][1], 'seen': [seen['91007,0'], seen['91008,0']]}, mask_ids=ORDER)
