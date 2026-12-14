"""Monta o comentário de qualidade do PR; sai com erro quando o código novo não passa."""

import json
import os
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

LIMIT = 20


def load(folder: Path, name: str):
    return json.loads((folder / name).read_text(encoding="utf-8"))


def table(header: list[str], rows: list[list[str]]) -> list[str]:
    return [f"| {' | '.join(header)} |", f"|{'---|' * len(header)}", *(f"| {' | '.join(r)} |" for r in rows), ""]


def new_issues(report: dict) -> list[list[str]]:
    return [[f"`{path}:{line}`", text.replace("|", "\\|")] for path, stats in sorted(report["src_stats"].items())
            for line, text in stats["violations"]]


def uncovered(report: dict) -> list[list[str]]:
    return [[f"`{path}`", f"{stats['percent_covered']:.0f}%", ", ".join(map(str, stats["violation_lines"]))]
            for path, stats in sorted(report["src_stats"].items()) if stats["violation_lines"]]


def main(folder: Path) -> int:
    min_new, min_total = int(os.environ["MIN_NEW_CODE"]), int(os.environ["MIN_TOTAL"])
    cover, ruff = load(folder, "cover-new.json"), load(folder, "ruff-new.json")
    total = float(ET.parse(folder / "coverage.xml").getroot().get("line-rate")) * 100
    issues, lines = new_issues(ruff), cover["total_num_lines"]
    fresh = cover["total_percent_covered"]
    repeated = [i for i in load(folder, "pylint.json") if i["symbol"] == "duplicate-code"]
    others = [i for i in load(folder, "pylint.json") if i["symbol"] != "duplicate-code"]
    passed = {"issues": not issues, "new": not lines or fresh >= min_new, "total": total >= min_total}
    mark = {True: "✅", False: "❌"}

    out = ["<!-- quality -->", f"## {mark[all(passed.values())]} Qualidade do código", ""]
    out += table(["", "Resultado", "Mínimo"], [
        [f"{mark[passed['issues']]} Problemas no código novo", str(len(issues)), "0"],
        [f"{mark[passed['new']]} Cobertura do código novo", f"{fresh}% de {lines} linhas" if lines else "sem linha nova", f"{min_new}%"],
        [f"{mark[passed['total']]} Cobertura total", f"{total:.1f}%", f"{min_total}%"],
        ["ℹ️ Trechos repetidos no app", str(len(repeated)), "só aviso"],
    ])
    if issues:
        out += ["### Problemas no código novo", "", *table(["Onde", "O quê"], issues[:LIMIT])]
    if missing := uncovered(cover):
        out += ["### Código novo sem teste", "", *table(["Arquivo", "Coberto", "Linhas sem teste"], missing[:LIMIT])]
    counts = Counter((i["code"], i["url"].rsplit("/", 1)[-1]) for i in load(folder, "ruff-all.json"))
    out += ["<details><summary>O que já existe no app (não bloqueia)</summary>", ""]
    out += table(["Regra", "O quê", "Quantos"], [[f"[{code}](https://docs.astral.sh/ruff/rules/{name})", name, str(n)]
                                                  for (code, name), n in counts.most_common()])
    out += [f"- `{i['path']}:{i['line']}` {i['message']}" for i in others]
    for item in repeated:
        places = [line.removeprefix("==") for line in item["message"].splitlines() if line.startswith("==")]
        out += [f"- Repetido: {' e '.join(f'`{place}`' for place in places)}"]
    out += ["", "</details>"]
    print("\n".join(out))
    return 0 if all(passed.values()) else 1


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
