"""What a scenario text means for the run: its plan (the phrase and the values of each line) and what the phrases ask of the
run (the state it starts from, the simulated world, the dialogs it promises). Nothing here is written by scenario: it is all
read from the phrases the text is made of."""

import json
import pathlib
from typing import Callable, NamedTuple


class World(NamedTuple):
    """The simulated world a phrase needs. `key` says which world it is: two phrases of one scenario that ask for different
    worlds cannot both be true. `prepare` is called right before the app is launched (see runner.Session.prepare)."""
    key: tuple
    prepare: Callable


def serial(lines: list[dict]) -> list[list]:
    """The plan: per line, [[phrase id, values], ...]. Wording, spacing and quotes do not show; a changed value does."""
    return [[[a['pattern'].id, a['params']] for a in line['actions']] for line in lines]


def derive(lines: list[dict]) -> tuple[dict, list[str]]:
    """({'start', 'world', 'dialogs'}, problems). The scenario starts fresh if any phrase needs it, else from the one state the
    phrases name, and has the one world they ask for."""
    starts, worlds, dialogs, problems = set(), {}, [], []
    for number, line in enumerate(lines, 1):
        for action in line['actions']:
            pattern, params = action['pattern'], action['params']
            starts |= {pattern.start} - {None}
            try:
                world = pattern.world(params) if callable(pattern.world) else pattern.world
            except (KeyError, ValueError) as error:
                problems.append(f'linha {number}: o mundo simulado não tem {error}')
                continue
            if world:
                worlds.setdefault(world.key, (world, number))
            if pattern.dialog and (text := pattern.dialog(params)) not in dialogs:
                dialogs.append(text)
    start = 'launch' if 'launch' in starts or not starts else sorted(starts)[0]
    if len(starts) > 1 and 'launch' not in starts:
        problems.append(f'as frases pedem estados de início diferentes: {sorted(starts)}')
    if len(worlds) > 1:
        problems.append('as frases pedem mundos simulados diferentes (linhas ' + ', '.join(str(n) for _, n in worlds.values()) + ')')
    world = next(iter(worlds.values()))[0] if worlds else None
    return {'start': start, 'world': world, 'dialogs': dialogs}, problems


def diff(old: list, new: list) -> list[str]:
    """What changed between an accepted plan and the current one, line by line."""
    notes = []
    for number in range(max(len(old), len(new))):
        before, after = (old[number] if number < len(old) else None), (new[number] if number < len(new) else None)
        if before != after:
            notes.append(f'linha {number + 1}: {before if before is not None else "(não havia)"} -> {after if after is not None else "(não há mais)"}')
    return notes


def check(scenarios: list[dict], dictionary, allowed_missing: list[str], references: pathlib.Path | None = None) -> dict:
    """Matches every essential scenario against the dictionary. A scenario with an unknown phrase is a failure, unless its id is
    on the list of ids accepted as not covered yet; one on that list whose phrases are all known is run all the same.
    References of a scenario that is gone are listed, never a failure."""
    covered, problems, missing = [], [], []
    for scenario in scenarios:
        lines, why = dictionary.read(scenario['text'])
        if not why:
            wanted, why = derive(lines)
        if why:
            (missing if scenario['id'] in allowed_missing else problems).append({'id': scenario['id'], 'title': scenario['title'], 'why': why})
        else:
            covered.append({'id': scenario['id'], 'title': scenario['title'], 'plan': serial(lines), 'start': wanted['start']})
    ids = {s['id'] for s in scenarios}
    unused = sorted(p.name for p in references.iterdir() if p.is_dir() and p.name not in ids) if references and references.is_dir() else []
    return {'covered': covered, 'problems': problems, 'missing': missing, 'allowed_missing': sorted(allowed_missing), 'unused_references': unused,
            'failing': bool(problems)}


def markdown(report: dict) -> str:
    """The job summary: what is covered, what has a phrase missing, what is wrong, and which references no scenario owns."""
    rows = [f'### Scenarios: {len(report["covered"])} covered, {len(report["missing"])} with no phrase yet (accepted), {len(report["problems"])} failing', '']
    for item in report['problems']:
        rows.append(f'- FAILS {item["id"]} ({item["title"]})')
        for why in item['why']:
            first, *rest = why.split('\n')
            rows += [f'  - {first}', *[f'    {line}' for line in rest]]
    for item in report['missing']:
        rows.append(f'- accepted {item["id"]} ({item["title"]}): {item["why"][0].split(chr(10))[0]}')
    if report['unused_references']:
        rows.append(f'- references with no scenario any more (not a failure): {", ".join(report["unused_references"])}')
    return '\n'.join(rows) + '\n'


def read_plan(path: pathlib.Path) -> list | None:
    return json.loads(path.read_text(encoding='utf-8')) if path.is_file() else None
