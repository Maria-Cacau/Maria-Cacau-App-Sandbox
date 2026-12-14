from regression_api import scenario
from screens_meta import notice, open_meta, search, send, send_label
from screens_meta_world import DATED, WORLD, sent_today, settle_posts


@scenario(start='launch', changes_settings=True, environment=WORLD)
def test_sends_a_paid_and_complete_order(ctx):
    ctx.step(open_meta)  # Dado: the fake order 91001,0 was paid today and has phone, e-mail, name, CEP and city
    ctx.step(lambda a: (search(a, '91001,0'), send(a)) and {'notice': notice(a)}, mask_ids=DATED)
    ctx.step(lambda a: {'sent_today_and_button_gone': notice(a) == sent_today() and send_label(a) is None, 'notice': notice(a)}, mask_ids=DATED)

    def meta_got_one(app):
        posts = settle_posts(app, 1)
        return {'meta_received_one': len(posts) == 1 and posts[0]['order'] == '91001-0' and posts[0]['event_name'] == 'Purchase' and posts[0]['user_data'] == ['country', 'ct', 'em', 'fn', 'ln', 'ph', 'st', 'zp'], 'posts': posts}

    ctx.step(meta_got_one, mask_ids=DATED)
