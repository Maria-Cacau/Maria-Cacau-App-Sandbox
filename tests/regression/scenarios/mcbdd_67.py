from regression_api import scenario
from screens_meta import notice, open_meta, search, send
from screens_meta_world import DATED, ORDER, WORLD, sent_today, settle_posts


@scenario(start='launch', changes_settings=True, environment=WORLD)
def test_double_click_on_send_sends_the_order_once(ctx):
    def found_ready(app):
        open_meta(app)
        search(app, '91001,0')
        if notice(app) != 'Pronto para enviar':
            raise AssertionError(f'expected Pronto para enviar, the screen says {notice(app)!r}')

    ctx.step(found_ready, mask_ids=ORDER)
    ctx.step(lambda a: send(a, double=True), mask_ids=DATED)

    def once_and_dated(app):
        posts = settle_posts(app, 1)
        return {'meta_got_it_once_and_the_date_shows': len(posts) == 1 and notice(app) == sent_today(), 'posts': posts, 'notice': notice(app)}

    ctx.step(once_and_dated, mask_ids=DATED)
