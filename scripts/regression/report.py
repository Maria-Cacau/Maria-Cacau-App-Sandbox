"""Builds the self-contained pt-BR HTML reports (one per scenario plus index.html) from a validated evidence dir.

Usage: report.py <evidence dir> <version>"""

import base64
import html
import io
import json
import os
import pathlib
import sys

from PIL import Image

import expected

STYLE = '''body{font:15px/1.45 system-ui,sans-serif;max-width:1280px;margin:auto;padding:16px;color:#222}
h1{margin-bottom:4px}.ok{color:#1a7f37}.bad{color:#c00}.badge{font-weight:700;padding:2px 10px;border-radius:12px;color:#fff}
.badge.ok{background:#1a7f37;color:#fff}.badge.bad{background:#c00;color:#fff}
img{max-width:100%;border:1px solid #bbb}.row{display:flex;gap:10px}figure{margin:0;flex:1}figcaption{font-size:13px;color:#555}
section{border-left:6px solid #1a7f37;padding-left:10px;margin:18px 0}section.fail{border-color:#c00}
table{border-collapse:collapse}td,th{border:1px solid #ccc;padding:4px 8px;text-align:left}small{color:#555}
.gherkin p{margin:2px 0}.kw{font-weight:700;color:#06c}'''
KEYWORD_PT = {'Dado': 'Dado', 'Quando': 'Quando', 'Então': 'Então', 'E': 'E'}


def embed(path: pathlib.Path, width: int = 1280) -> str:
    image = Image.open(path).convert('RGB')
    if image.width > width:
        image = image.resize((width, image.height * width // image.width), Image.LANCZOS)
    buffer = io.BytesIO()
    image.save(buffer, 'PNG', optimize=True)
    return 'data:image/png;base64,' + base64.b64encode(buffer.getvalue()).decode()


def embed_gif(path: pathlib.Path) -> str:
    return 'data:image/gif;base64,' + base64.b64encode(path.read_bytes()).decode()


def badge(ok: bool) -> str:
    return f'<span class="badge {"ok" if ok else "bad"}">{"APROVADO" if ok else "REPROVADO"}</span>'


def page(title: str, body: str) -> str:
    return f'<!doctype html><html lang="pt-BR"><meta charset="utf-8"><title>{html.escape(title)}</title><style>{STYLE}</style><body>{body}</body></html>'


def step_html(folder: pathlib.Path, step: dict) -> str:
    figures = [('Imagem atual', folder / step['shot'])]
    if not step['image']['identical'] and (folder / f'ref-{step["shot"]}').is_file():
        figures += [('Referência', folder / f'ref-{step["shot"]}')]
        if (folder / f'diff-{step["shot"]}').is_file():
            figures += [('Diferença (vermelho = mudou, azul = mascarado)', folder / f'diff-{step["shot"]}')]
    elif step['image']['changed'] == -1 and not (folder / f'ref-{step["shot"]}').is_file():
        pass  # no reference: the problem list says so
    images = ''.join(f'<figure><img src="{embed(path)}"><figcaption>{name}</figcaption></figure>' for name, path in figures)
    problems = ''.join(f'<li class="bad">{html.escape(p)}</li>' for p in step['problems'])
    reads = ', '.join(f'{html.escape(str(k))} = {html.escape(str(v))}' for k, v in step['reads'].items()) or 'nada lido neste passo'
    image = step['image']
    detail = 'idêntica à referência' if image['identical'] else (f'{image["changed"]} px diferentes, pior bloco {image["tile"]}' if image['changed'] >= 0 else 'sem referência')
    return (f'<section class="{"" if step["ok"] else "fail"}"><h3>Passo {step["n"]}: {html.escape(step["keyword"])} {html.escape(step["text"])} {badge(step["ok"])}</h3>'
            f'<p><small>Lido pela UI Automation: {reads}<br>Imagem: {detail} · {step["seconds"]} s</small></p>'
            f'<ul>{problems}</ul><div class="row">{images}</div></section>')


def scenario_page(folder: pathlib.Path, result: dict, scenario: dict, version: str) -> str:
    lines = expected.parse(scenario['text'])['lines']
    gherkin = ''.join(f'<p><span class="kw">{KEYWORD_PT[x["keyword"]]}</span> {html.escape(x["text"])}</p>' for x in lines)
    gif = f'<img src="{embed_gif(folder / "run.gif")}" alt="Gravação da janela do app">' if result.get('has_gif') else '<p class="bad">Sem GIF.</p>'
    rows = ''.join(f'<tr><td>{html.escape(e["key"])}</td><td>{html.escape(str(e["value"]))}</td><td>{html.escape(str(e["read"]))}</td>'
                   f'<td class="{"ok" if e["status"] == "ok" else "bad"}">{"confere" if e["status"] == "ok" else html.escape(e["status"])}</td></tr>'
                   for e in result['expectations'])
    problems = ''.join(f'<li class="bad">{html.escape(p)}</li>' for p in result['problems'])
    steps = ''.join(step_html(folder, s) for s in result['steps'])
    body = (f'<p><a href="index.html">← índice</a></p><h1>{result["id"]} — {html.escape(result["title"])}</h1><p>{badge(result["ok"])} · app v{html.escape(version)} · '
            f'teste <code>{html.escape(result["test"])}</code> · {result.get("seconds", 0)} s</p>{gif}'
            f'<h2>Cenário</h2><div class="gherkin">{gherkin}</div>'
            f'<h2>Valores esperados × lidos</h2><table><tr><th>valor</th><th>esperado</th><th>lido</th><th>resultado</th></tr>{rows}</table>'
            f'{"<h2>Problemas</h2><ul>" + problems + "</ul>" if problems else ""}<h2>Passos</h2>{steps}')
    return page(f'{result["id"]} — {result["title"]}', body)


def index_page(summary: dict, version: str) -> str:
    results = summary['results']
    passed = sum(r['ok'] for r in results)
    rows = ''.join(f'<tr><td><a href="{r["id"]}.html">{r["id"]}</a></td><td>{html.escape(r["title"])}</td><td>{badge(r["ok"])}</td>'
                   f'<td>{len(r["steps"])}</td><td>{len(r["problems"])}</td></tr>' for r in results)
    missing = ''.join(f'<li>{m["id"]} — {html.escape(m["title"])}</li>' for m in summary['missing'])
    warning = ''
    if summary['source'] != 'notion-api':
        warning = '<p class="bad"><b>Atenção:</b> os cenários vieram do snapshot versionado, não do Notion ao vivo.</p>'
    allow = 'permitido por allow-missing' if summary['allow_missing'] else 'reprova (allow-missing = false)'
    body = (f'<h1>Evidências de regressão — app v{html.escape(version)}</h1>'
            f'<p>Commit {html.escape(os.environ.get("GITHUB_SHA", "?")[:10])} · run {html.escape(os.environ.get("GITHUB_RUN_ID", "local"))} · gerado em {html.escape(summary["generated"])} · cenários lidos de: {html.escape(summary["source"])}</p>{warning}'
            f'<h2>Totais</h2><p>{len(results)} cenários validados · <b class="ok">{passed} aprovados</b> · <b class="bad">{len(results) - passed} reprovados</b> · '
            f'{len(summary["missing"])} essenciais sem teste ({allow})</p>'
            f'<table><tr><th>ID</th><th>Cenário</th><th>Resultado</th><th>Passos</th><th>Problemas</th></tr>{rows}</table>'
            f'<h2>Essenciais sem teste (não cobertos): {len(summary["missing"])}</h2><ul>{missing}</ul>')
    return page('Evidências de regressão', body)


def main(evidence: str, version: str, scenarios_file: str) -> int:
    root = pathlib.Path(evidence)
    summary = json.loads((root / 'results.json').read_text(encoding='utf-8'))
    scenarios = {s['id']: s for s in json.loads(pathlib.Path(scenarios_file).read_text(encoding='utf-8'))['scenarios']}
    for result in summary['results']:
        folder = root / result['id']
        if not (folder / 'scenario.json').is_file():
            continue
        (root / f'{result["id"]}.html').write_text(scenario_page(folder, result, scenarios[result['id']], version), encoding='utf-8')
    (root / 'index.html').write_text(index_page(summary, version), encoding='utf-8')
    return 0


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:4]))
