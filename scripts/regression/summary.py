"""Prints the short Markdown table for the job summary. Usage: summary.py <evidence dir>"""

import json
import pathlib
import sys

results = json.loads((pathlib.Path(sys.argv[1]) / 'results.json').read_text(encoding='utf-8'))
rows = ['| Cenário | Resultado | Passos | Maior diferença (px) | Problemas |', '|---|---|---|---|---|']
for r in results['results']:
    worst = max([s['image']['changed'] for s in r['steps']] or [0])
    rows.append(f'| {r["id"]} — {r["title"]} | {"APROVADO" if r["ok"] else "REPROVADO"} | {len(r["steps"])} | {worst} | {len(r["problems"])} |')
passed = sum(r['ok'] for r in results['results'])
rows += ['', f'{passed} de {len(results["results"])} cenários aprovados; {len(results["missing"])} essenciais sem teste '
         f'({"permitido por allow-missing" if results["allow_missing"] else "reprova"}). Cenários lidos de: {results["source"]}.']
for r in results['results']:
    rows += [f'- {r["id"]}: {p}' for p in r['problems']]
print('\n'.join(rows))
