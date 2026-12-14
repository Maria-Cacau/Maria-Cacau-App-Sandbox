from regression_api import scenario
from screens_meta import notice, open_meta, search, send, send_label
from screens_meta_world import DATED, WORLD, sent_today, settle_posts


@scenario(start='launch', changes_settings=True, environment=WORLD)
def test_an_order_with_incomplete_data_is_sent_with_what_exists(ctx):
    ctx.step(open_meta)  # Dado: the fake order 91007,0 is paid and has only a phone and a first name
    ctx.step(lambda a: (search(a, '91007,0'), send(a)) and {'notice': notice(a)}, mask_ids=DATED)
    ctx.step(lambda a: {'sent_today_and_button_gone': notice(a) == sent_today() and send_label(a) is None, 'notice': notice(a)}, mask_ids=DATED)

    def once_with_the_existing_data(app):
        posts = settle_posts(app, 1)
        return {'meta_got_one_with_the_data_that_exists': len(posts) == 1 and posts[0]['order'] == '91007-0' and posts[0]['user_data'] == ['country', 'fn', 'ph'], 'posts': posts}

    ctx.step(once_with_the_existing_data, mask_ids=DATED)
