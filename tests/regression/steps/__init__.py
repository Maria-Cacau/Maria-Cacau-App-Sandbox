"""The dictionary of phrases of the release regression: one pattern with values, one function that acts on or reads the app.

A scenario is only its text in Notion; it runs when every line is a phrase of this dictionary (or several joined by " e ").
A new scenario made of known phrases needs no code here. A new phrase is one decorated function in the module of its screen.
The list of phrases is PHRASES.md, written from this dictionary."""

from phrases import Dictionary
from scenes.meta import date_mask

from . import values

DICTIONARY = Dictionary()
values.register(DICTIONARY)

# What moves by itself, hidden from every comparison (optional: only where the control is on the screen). The dates the screens
# propose, the build details in Configurações and the dates the Meta screen prints. The dates of the Meta screen are compared as text
# by its phrases; the build details (version, branch, commit) are only hidden: no phrase reads them.
DICTIONARY.masks = ('?status_bar.trailing', '?products.date_start.field', '?products.date_end.field', '?deliveries.date.field', '?updates.details',
                    date_mask('meta.order', required=False), date_mask('meta.notice', required=False))
# While a dialog the scenario promises is open, the button that asked for it keeps its animated spinner.
DICTIONARY.dialog_masks = ('?products.query', '?meta.search')

from . import (
                    common,  # noqa: E402,F401  (each registers its phrases)
                    deliveries,
                    meta,
                    opening,
                    products,
                    settings,
)
