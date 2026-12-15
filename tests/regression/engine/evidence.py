"""The files around results.json: the checksum list, the job summary table and the human report."""

import base64
import hashlib
import json
import pathlib

import verdict

TEMPLATES = pathlib.Path(__file__).resolve().parent / 'report-template'
SCREENS = ('Abertura', 'Produtos', 'Entregas', 'Meta', 'Configurações', 'Atualização')  # the order of the report; any other screen goes last


def sums(root: pathlib.Path) -> int:
    """Writes SHA256SUMS for every file of the evidence dir; returns the number of files."""
    files = sorted(p for p in root.rglob('*') if p.is_file() and p.name != 'SHA256SUMS')
    lines = ''.join(f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(root).as_posix()}\n' for p in files)
    # newline='\n': on Windows the default would write CRLF, and `sha256sum -c` on Linux reads the CR as part of the file name.
    (root / 'SHA256SUMS').write_text(lines, encoding='utf-8', newline='\n')
    return len(files)


def summary(results: dict) -> str:
    rows = ['| Cenário | Resultado | Passos | Maior diferença (px) | Problemas |', '|---|---|---|---|---|']
    for r in results['results']:
        worst = max([s['image']['changed'] for s in r['steps']] or [0])
        rows.append(f'| {r["id"]} — {r["title"]} | {"APROVADO" if r["ok"] else "REPROVADO"} | {len(r["steps"])} | {worst} | {len(r["problems"])} |')
    passed = sum(r['ok'] for r in results['results'])
    rows += ['', f'{passed} de {len(results["results"])} cenários aprovados; {len(results["missing"])} essenciais sem frase ainda (na lista de aceitos). Cenários lidos de: {results["source"]}.']
    if results.get('installer'):
        rows.append(f'Instalador: {results["installer"]["file"]} (sha256 {results["installer"]["sha256"]}).')
    if results['missing']:
        rows += ['', 'Sem frase ainda (não cobertos):'] + [f'- {m["id"]} — {m["title"]}' for m in results['missing']]
    rows += [f'- {r["id"]}: {p}' for r in results['results'] for p in r['problems']]
    if results.get('unused_references'):
        rows.append(f'- referências sem cenário (não reprova): {", ".join(results["unused_references"])}')
    return '\n'.join(rows)


def data_uri(path: pathlib.Path) -> str:
    kind = {'.png': 'image/png', '.gif': 'image/gif'}[path.suffix]
    return f'data:{kind};base64,{base64.b64encode(path.read_bytes()).decode("ascii")}'


def script_json(value) -> str:
    """JSON that can sit inside a <script> tag: the data cannot close it."""
    return json.dumps(value, ensure_ascii=False).replace('</', '<\\/')


def fill(template: pathlib.Path, **parts: str) -> str:
    page = template.read_text(encoding='utf-8')
    for key, text in parts.items():
        placeholder = f'__{key.upper()}__'
        if placeholder not in page:
            raise ValueError(f'the report template {template} has no {placeholder} placeholder')
        page = page.replace(placeholder, text)
    return page


def style(templates: pathlib.Path) -> dict[str, str]:
    """The stylesheet both pages share; nothing when the templates bring their own."""
    sheet = templates / 'style.css'
    return {'style': sheet.read_text(encoding='utf-8')} if sheet.is_file() else {}


def reading_order(result: dict) -> tuple:
    """Failed scenarios first, then by screen; the sort is stable, so inside a screen the order of the ids stays."""
    screen = result.get('screen', '')
    return result['ok'], SCREENS.index(screen) if screen in SCREENS else len(SCREENS), screen


def image_names(result: dict) -> list[str]:
    shots = [image['shot'] for step in result['steps'] for image in (step, *step.get('photos', []))]
    return ['run.gif'] + [prefix + shot for shot in shots for prefix in ('', 'ref-', 'diff-')]


def report(root: pathlib.Path, templates: pathlib.Path = TEMPLATES) -> pathlib.Path:
    """The human report: index.html (totals, the scenarios, what is uncovered) and one self-contained
    <id>.html per scenario (GIF, scenario text, steps with expected x read; images embedded, so a double click opens it).
    The templates hold the whole look and do all the rendering from results.json, so replacing them changes the
    report without touching the engine. The index gets results.json in reading order plus `approved`, the verdict;
    a scenario page gets the same JSON reduced to its scenario, the ids of its neighbours (`previous`, `next`) and the
    images of that scenario by file name."""
    results = json.loads((root / 'results.json').read_text(encoding='utf-8'))
    results['results'].sort(key=reading_order)
    results['approved'] = verdict.verdict(results)[0]
    look = style(templates)
    ids = [None, *(result['id'] for result in results['results']), None]
    for place, result in enumerate(results['results'], start=1):
        folder = root / result['id']
        assets = {name: data_uri(folder / name) for name in image_names(result) if (folder / name).is_file()}
        data = {**results, 'results': [result], 'previous': ids[place - 1], 'next': ids[place + 1]}
        page = fill(templates / 'scenario.html', results=script_json(data), assets=script_json(assets), **look)
        (root / f'{result["id"]}.html').write_text(page, encoding='utf-8')
    out = root / 'index.html'
    out.write_text(fill(templates / 'index.html', results=script_json(results), **look), encoding='utf-8')
    return out


def bundle(root: pathlib.Path, templates: pathlib.Path = TEMPLATES) -> pathlib.Path:
    """The whole report in one file, next to the evidence dir: GitHub opens an artifact in the browser only when it is
    a single file. It carries the pages `report` wrote, so it stays out of the evidence dir and of its checksums."""
    results = json.loads((root / 'results.json').read_text(encoding='utf-8'))
    names = ['index.html', *(f'{result["id"]}.html' for result in results['results'])]
    pages = {name: (root / name).read_text(encoding='utf-8') for name in names}
    out = root.parent / f'evidencias-{results["version"]}.html'
    out.write_text(fill(templates / 'bundle.html', pages=script_json(pages)), encoding='utf-8')
    return out
