import pathlib

from regression_api import scenario
from screens import FILES, choose_file, copied, open_products, query, set_period

SAVED = FILES / 'resumo-produtos.txt'


@scenario(start='products-empty')
def test_save_writes_the_report_to_the_chosen_file(ctx):
    start, end = ctx.value('date_start'), ctx.value('date_end')
    ctx.step(lambda a: (open_products(a), set_period(a, start, end), query(a))[1])

    def save_to_a_file(app):
        FILES.mkdir(parents=True, exist_ok=True)
        SAVED.unlink(missing_ok=True)
        app.click('products.save')
        choose_file(app, SAVED)
        if not app.until(lambda: SAVED.is_file() and SAVED.stat().st_size > 0, 15):
            nearby = sorted(str(p) for root in (FILES, FILES.parent, pathlib.Path.home(), pathlib.Path.cwd()) for p in root.glob('*.txt'))
            raise RuntimeError(f'{SAVED} was not created; text files nearby: {nearby}; open dialogs: {app.dialogs()}')

    ctx.step(save_to_a_file)

    def same_text_as_copy(app):
        saved = SAVED.read_bytes().decode('utf-8-sig').replace('\r\n', '\n')
        return {'file_equals_copy': saved == copied(app, 'products.copy'), 'file': saved}

    ctx.step(same_text_as_copy)
