"""Replay the predeclared held-out evaluation without selecting any fields."""
import json
from pathlib import Path

from .adapters import AeroPruner
from .compare import compare
from .core import canonical, describe, score, summary
from .policy import observe
from .protocol import POLICY_SHA, development, load_locked, require
from .suite import NAMES


def results(live=False):
    records, manifest = load_locked()
    policy, _, _ = development()
    pruner = AeroPruner() if live else None
    tables = {}
    for record in records:
        visible = record["input"]
        views = observe(visible["observation"], policy["fields"], pruner)
        for key, value in views.items():
            row = {k: record[k] for k in ("case", "correct", "family")}
            row["input"] = {**visible, "observation": value}
            row["meta"] = {k: record[k] for k in ("control", "pair")}
            tables.setdefault(key, []).append(row)
    report = {"schema": 2, "policy_sha256": POLICY_SHA, "sealed": manifest["sealed"],
              "description": "Local app decisions. Empirical forced-choice ceilings only.",
              "aerobrowse": pruner.info if live else None,
              "counts": {}, "families": {}, "pairs": [], "leakage": {}, "checks": []}
    inv = manifest["inventory"]
    for key in ("control_context_deltas", "overlap", "first_world_gold_positions"):
        report["leakage"][key] = inv[key]

    def subset(indices):
        rows = {key: [ds[i] for i in indices] for key, ds in tables.items()}
        changes = {"labels_to_restored": compare(rows["labels"], rows["restored"])}
        if live:
            changes["pruner_to_supplemented"] = compare(rows["aerobrowse"], rows["supplemented"])
        return {"scores": {key: summary(score(ds)) for key, ds in rows.items()}, "changes": changes}

    for name, flag in (("probes", False), ("controls", True), ("all", None)):
        positions = [i for i, row in enumerate(records) if flag is None or row["control"] == flag]
        report["counts"][name] = subset(positions)
    for family in sorted({x["family"] for x in records}):
        report["families"][family] = subset([i for i, x in enumerate(records) if x["family"] == family])
    for i in range(0, len(records), 2):
        p = records[i]
        stats = subset([i, i+1])["scores"]
        report["pairs"].append({"id": p["pair"], "family": p["family"], "control": p["control"],
                                "cases": [p["case"], records[i+1]["case"]], "scores": stats})
        if p["control"] and any(s["conflict_count"] for s in stats.values()):
            report["checks"].append("negative control collision: " + p["pair"])
    for key, stats in report["counts"]["all"]["scores"].items():
        if stats["distinct"] != sum(p["scores"][key]["distinct"] for p in report["pairs"]):
            report["checks"].append("cross-pair overlap: " + key)
    for name, change in report["counts"]["all"]["changes"].items():
        if change["new_pairs"]:
            report["checks"].append("new contradictions: " + name)
    return report, tables, records


def publish(folder, report, tables, records):
    folder.mkdir(exist_ok=True, parents=True)
    if (folder / "aerobrowse.jsonl").exists() and "aerobrowse" not in tables:
        raise ValueError("choose a clean --out directory to avoid stale integration evidence")
    for key, rows in {**tables, "worlds": records}.items():
        (folder / (key + ".jsonl")).write_bytes("".join(canonical(r) + "\n" for r in rows).encode())
    (folder / "report.json").write_bytes((json.dumps(report, indent=2) + "\n").encode())


def evaluate(args):
    report, tables, records = results(args.aerobrowse)
    publish(args.out, report, tables, records)
    for group, stats in report["counts"].items():
        print(f"Held-out {group} | one forced decision")
        for key, result in stats["scores"].items():
            print(describe(NAMES[key], result))
    print("\n".join(report["checks"]) or "Protocol checks passed.")
    return int(bool(args.check and report["checks"]))


def register(commands):
    cmd = commands.add_parser("evaluate", help="replay the sealed local-app decisions")
    cmd.add_argument("--out", type=Path, default=Path("blindspot-holdout"))
    cmd.add_argument("--check", action="store_true", help="fail on controls or new conflicts")
    cmd.add_argument("--aerobrowse", action="store_true", help="include the pinned local Python pruner")
    cmd.set_defaults(run=evaluate)
