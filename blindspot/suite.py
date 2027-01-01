"""Re-encode the same worlds under fixed observation contracts and rerun them."""
from __future__ import annotations

import hashlib
import json
import platform
from pathlib import Path

from . import __version__
from .adapters import AeroPruner, FixtureReader
from .core import canonical, describe, score, summary
from .fixtures import scenarios


NAMES = {
    "labels": "Labels + IDs",
    "restored": "Labels + fields",
    "source": "HTML source",
    "aerobrowse": "AeroBrowse pruner",
    "supplemented": "Pruner + our fields",
}


def _row(family, world, observation):
    return {
        "case": world.case, "family": family, "correct": world.correct,
        "input": {"task": world.task, "actions": world.actions, "history": world.history,
                  "modalities": world.modalities, "tools": world.tools, "observation": observation},
    }


def _totals(data):
    return {key: summary(score(rows)) for key, rows in data.items()}


def evaluate(with_aero=False):
    aero = AeroPruner() if with_aero else None
    fields = set()
    jobs = []
    for family, spec, worlds in scenarios():
        readers = [FixtureReader(w.html) for w in worlds]
        labels = [_row(family, w, r.labels) for w, r in zip(worlds, readers)]
        trials = {}
        if score(labels)["conflict_count"]:
            # Try each extracted field independently. Nothing here reads spec.field.
            for key in sorted(set.union(*(r.available for r in readers))):
                trial = [_row(family, w, r.project([key])) for w, r in zip(worlds, readers)]
                trials[key] = summary(score(trial))
                if trials[key]["conflict_count"] == 0:
                    fields.add(key)
        jobs.append((family, spec.slug, worlds, readers, labels, trials))

    # Apply ONE shared projection to every page, including controls. A per-case
    # choice of fields could itself reveal the answer or a hidden case label.
    fields = sorted(fields)
    keys = list(NAMES) if aero else ["labels", "restored", "source"]
    datasets = {key: [] for key in keys}
    pairs = []
    for family, slug, worlds, readers, labels, trials in jobs:
        views = {key: [] for key in keys}
        views["labels"] = labels
        hashes = []
        for world, reader in zip(worlds, readers):
            hashes.append(hashlib.sha256(world.html.encode()).hexdigest())
            projected = reader.project(fields)
            views["restored"].append(_row(family, world, projected))
            views["source"].append(_row(family, world, world.html))
            if aero:
                payload = aero.observe(world.html, [x["id"] for x in reader.labels])
                views["aerobrowse"].append(_row(family, world, payload))
                views["supplemented"].append(_row(family, world, {
                    "pruner": payload, "blindspot_projection": projected,
                }))
        for key in keys:
            datasets[key].extend(views[key])
        pairs.append({"id": slug, "family": family, "cases": [w.case for w in worlds],
                      "page_sha256": hashes, "trials": trials,
                      "fixes": [k for k, r in trials.items() if not r["conflict_count"]],
                      "scores": _totals(views)})
    families = {}
    for family in dict.fromkeys(p["family"] for p in pairs):
        selected = [p for p in pairs if p["family"] == family]
        families[family] = {
            "pairs": len(selected),
            "scores": _totals({k: [r for r in rows if r["family"] == family]
                               for k, rows in datasets.items()}),
        }
    report = {
        "schema": 1, "version": __version__, "python": platform.python_version(),
        "scope": "Empirical forced-choice ceilings. No policy or model evaluated.",
        "authored_pairs": len(pairs), "generated_variants": 0,
        "distinct_page_sources": len({h for p in pairs for h in p["page_sha256"]}),
        "fields": fields, "scores": _totals(datasets), "families": families, "pairs": pairs,
        "aerobrowse": aero.info if aero else None,
    }
    return report, datasets


def regressions(report):
    """Gate on individual expected controls and conflicts, not just a net delta."""
    issues = []
    if report["authored_pairs"] != 62 or len({p["id"] for p in report["pairs"]}) != 62:
        issues.append("expected 62 distinct authored pairs")
    for p in report["pairs"]:
        hidden = p["family"] == "Hidden context"
        control = p["family"] == "Controls"
        for key, stats in p["scores"].items():
            # A real adapter is allowed to improve or change its output.
            if key == "aerobrowse" and not control and not hidden:
                continue
            expected = int(hidden or (key == "labels" and not control))
            if stats["conflict_count"] != expected:
                issues.append(f"{p['id']} / {key}: expected {expected} conflicts")
        if not control and not hidden and not p["fixes"]:
            issues.append(f"{p['id']}: no verified field")
    for key, stats in report["scores"].items():
        for measure in ("best", "distinct", "total", "conflict_count"):
            if stats[measure] != sum(p["scores"][key][measure] for p in report["pairs"]):
                issues.append(f"{key}: unintended overlap between pairs ({measure})")
    return issues


def save_run(folder: Path, report, datasets):
    from .render import render_demo
    folder.mkdir(parents=True, exist_ok=True)
    known = {f"{key}.jsonl" for key in NAMES}
    stale = {p for p in known if (folder / p).exists() and p[:-6] not in datasets}
    if stale:
        raise ValueError("output contains other representation files. Choose a clean --out directory")
    for key, rows in datasets.items():
        body = "".join(canonical(r) + "\n" for r in rows)
        (folder / f"{key}.jsonl").write_bytes(body.encode())
    (folder / "report.json").write_bytes((json.dumps(report, indent=2) + "\n").encode())
    (folder / "index.html").write_bytes(render_demo(report, datasets).encode())


def demo(args):
    report, datasets = evaluate(args.aerobrowse)
    problems = regressions(report) if args.check else []
    save_run(args.out, report, datasets)
    print(f"Blindspot | {report['authored_pairs']} authored pairs | one forced choice | no model")
    for key, stats in report["scores"].items():
        print(describe(NAMES[key], stats))
    first = report["pairs"][0]
    a, b = datasets["labels"][:2]
    print(f"\n{a['input']['task']}  |  same labels, different answers")
    print(f"  {a['case']} -> {a['correct']}   {b['case']} -> {b['correct']}")
    print(f"  Restoring {', '.join(first['fixes'])} changes the sample ceiling from "
          f"{first['scores']['labels']['best']}/2 to {first['scores']['restored']['best']}/2.")
    print(f"\nOffline report: {args.out / 'index.html'}")
    if args.check:
        print("Regression check passed." if not problems else "\n".join(problems))
    return int(bool(problems))
