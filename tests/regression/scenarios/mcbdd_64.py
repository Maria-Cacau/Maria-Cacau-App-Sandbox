from regression_api import scenario
from screens_meta import can_send, notice, open_meta, search
from screens_meta_world import DATED, WORLD, outside_window


@scenario(start='launch', changes_settings=True, environment=WORLD)
def test_the_seventh_day_after_payment_still_counts_the_eighth_does_not(ctx):
    ctx.step(open_meta)  # Dado: 91003,0 was paid 7 days ago and 91004,0 8 days ago (the sheet's dates are set from today when the run starts)
    seen = {}

    def search_both(app):
        search(app, '91003,0')
        seen['last_day'] = notice(app)
        ctx.photo('91003', DATED)
        search(app, '91004,0')

    ctx.step(search_both, mask_ids=DATED)
    ctx.step(lambda a: {'seventh_day_is_ready': seen['last_day'] == 'Pronto para enviar', 'notice_91003': seen['last_day']}, mask_ids=DATED)
    ctx.step(lambda a: {'eighth_day_is_outside_the_window': notice(a) == outside_window(8) and not can_send(a), 'notice': notice(a), 'expected': outside_window(8)}, mask_ids=DATED)
