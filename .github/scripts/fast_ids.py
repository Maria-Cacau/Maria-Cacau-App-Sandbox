"""The scenario ids a `fast-<n>-<n>...` label asks for, as MCBDD-<n> separated by spaces; empty for a plain `fast` label."""

import os
import re
import sys

label = sys.argv[1] if len(sys.argv) > 1 else ''
ids = ' '.join(f'MCBDD-{n}' for n in re.findall(r'\d+', label))
with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as out:
    out.write(f'only={ids}\n')
print(f'label {label!r} -> only={ids!r}')
