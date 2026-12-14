"""Stand-in for scripts/regression/app.py so run.py and the scenario tests can run on any machine."""

import types

import numpy as np
from PIL import Image

DATA = {('07/12/2026', '13/12/2026'): ({'orders': 3, 'items': 80, 'unique': 3}, {'Bombom': 30, 'Pirulito': 25, 'Trufa': 25})}


class Element:
    def __init__(self, app, auto_id):
        self.app, self.auto_id = app, auto_id

    def click_input(self):
        if self.auto_id == 'products.query':
            self.app.queried = True

    def window_text(self):
        return self.app.text_of(self.auto_id)

    def descendants(self, control_type=None):
        rows = DATA[(self.app.dates['products.date_start.field'], self.app.dates['products.date_end.field'])][1]
        return [types.SimpleNamespace(window_text=lambda v=v: v) for name, units in rows.items() for v in (name, f'{units} un')]


class App:
    def __init__(self):
        self.dates = {'products.date_start.field': '14/12/2026', 'products.date_end.field': '20/12/2026'}
        self.queried = False

    def launch(self): pass
    def kill(self): pass
    def bounds(self): return (0, 0, 120, 80)
    def dialogs(self): return []
    def until(self, condition, seconds=20): return bool(condition())
    def find(self, auto_id): return Element(self, auto_id)
    def rect_of(self, auto_id): return [1, 2, 30, 20]
    def read_date(self, auto_id): return self.dates[auto_id]
    def set_date(self, auto_id, value): self.dates[auto_id] = value

    def ids(self):
        return {'products.screen_marker'} | (set() if self.queried else {'products.empty_state'})

    def screen_ids(self, key): return {i for i in self.ids() if i.startswith(key)}

    def text_of(self, auto_id):
        if auto_id == 'status_bar.text':
            return 'Credenciais: configuradas     Planilha selecionada: Planilha de teste'
        cards = DATA[(self.dates['products.date_start.field'], self.dates['products.date_end.field'])][0]
        return str(cards[{'products.stat_orders.value': 'orders', 'products.stat_items.value': 'items', 'products.stat_unique.value': 'unique'}[auto_id]])

    def shot(self, path):
        Image.fromarray(np.full((80, 120, 3), 240, np.uint8)).save(path)
        return (120, 80)


class Recorder:
    def __init__(self, bounds): pass
    def start(self): pass

    def save(self, path):
        Image.new('P', (16, 16)).save(path)


def install(path): pass
