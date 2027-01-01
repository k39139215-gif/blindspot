"""Independently validate the release captures. No package or adapter imports.

Run python tools/independent_check.py from a source checkout. The optional
--baseline takes the original per-file SHA-256 manifest from the workspace.
An invariant failure exits nonzero, even under python -O.
"""
from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
from html.parser import HTMLParser
from itertools import combinations, groupby
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCKS = ROOT / "blindspot" / "locks"
CAPTURES = {"development": ROOT / "evidence/run", "holdout": ROOT / "evidence/v2/holdout"}
VIEWS = ("labels", "restored", "source", "aerobrowse", "supplemented")
CHANGES = {"labels_to_restored": ("labels", "restored"),
           "pruner_to_supplemented": ("aerobrowse", "supplemented")}
PINS = {
    "development": "dc863152ab9bb952c7d39e9ca7a4a39f091823fec8259f5aa4a23b9d9c85f013",
    "holdout": "f077fdaf86d5b4d51d238a933382053e5f337b3258e6e11734be59019d782476",
    "policy": "cdf51149b8bf16b389dae3947472ab06f04f1449adf4532bb71bc15852fa6407",
}
TELEMETRY = ("title", "original_chars", "pruned_chars", "reduction_pct")


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def compact(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def read_rows(path):
    rows = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        # These frozen exports use canonical JSON. Refuse lossy numeric parsing
        # or duplicate object keys instead of silently changing equality.
        require(line == compact(row), f"noncanonical row in {path.name}")
        require(row["case"] not in rows and row.get("weight", 1) == 1, f"bad case in {path.name}")
        rows[row["case"]] = row
    return rows


def inspect_rows(view, ids):
    # Evaluate all available constant actions separately on each input class.
    # Also compute the contradictory pair set directly in quadratic time.
    observations = {k: compact(view[k]["input"]) for k in ids}
    best = distinct = conflicts = 0
    for _, group in groupby(sorted(ids, key=observations.get), key=observations.get):
        cases = list(group)
        actions = view[cases[0]]["input"]["actions"]
        attainable = max(sum(view[k]["correct"] == a["id"] for k in cases) for a in actions)
        distinct += 1
        conflicts += int(attainable < len(cases))
        best += attainable
    crossed = {(a, b) for a, b in combinations(sorted(ids), 2)
               if observations[a] == observations[b] and view[a]["correct"] != view[b]["correct"]}
    return ({"rows": len(ids), "distinct": distinct, "best": best, "total": len(ids),
             "lost": len(ids) - best, "conflict_count": conflicts}, crossed)


def verify_counts(data, ids, reported):
    scores, contradictory, changes = {}, {}, {}
    for name in VIEWS:
        scores[name], contradictory[name] = inspect_rows(data[name], ids)
        require(scores[name] == reported["scores"][name], f"score mismatch for {name}")
    for key, (before, after) in CHANGES.items():
        a, b = contradictory[before], contradictory[after]
        changes[key] = {"resolved_pairs": len(a - b), "persistent_pairs": len(a & b), "new_pairs": len(b - a)}
        if "changes" in reported:
            found = reported["changes"][key]
            require(found["before"] == scores[before] and found["after"] == scores[after], key)
            require(all(found[k] == n for k, n in changes[key].items()), f"pair delta mismatch for {key}")
            for prefix, expected in (("resolved", a - b), ("new", b - a)):
                rows = found[prefix + "_examples"]
                require({tuple(sorted(x["cases"])) for x in rows} == expected, "incorrect pair examples")
    return {"scores": scores, "changes": changes}


class Page(HTMLParser):
    """Read element IDs directly from the frozen HTML without the release parser."""
    def __init__(self, html):
        self.nodes = []
        super().__init__()
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag in ("input", "a", "button"):
            self.nodes.append((tag, dict(attrs)["id"]))


def mapping(data, case):
    source = data["source"][case]
    inputs = source["input"]
    require({"task", "history", "modalities", "tools", "actions", "observation"} <= set(inputs), case)
    observations = {}
    for key in VIEWS:
        row = data[key][case]
        observations[key] = row["input"]["observation"]
        expected = {**source, "input": {**inputs, "observation": observations[key]}}
        require(compact(row) == compact(expected), f"changed context in {key} for {case}")
    elements = Page(observations["source"]).nodes
    ordered_ids = [target for _, target in elements]
    bindings = {a["id"]: a["target"] for a in inputs["actions"] if a["operation"] == "choose"}
    require(len(bindings) == len(inputs["actions"]) == len(elements) == len(set(ordered_ids)) == 2, case)
    require(set(bindings.values()) == set(ordered_ids) and source["correct"] in bindings, case)
    for name in ("labels", "restored"):
        require([x["id"] for x in observations[name]] == ordered_ids, f"bad {name} order")
    payload = observations["aerobrowse"]
    actions = payload["actions"]
    require([(a["tag"], a["id_attr"]) for a in actions] == elements, f"bad pruner mapping for {case}")
    require([a["id"] for a in actions] == [1, 2], f"bad pruner indices in {case}")
    require(observations["supplemented"] == {"blindspot_projection": observations["restored"],
                                              "pruner": payload}, case)


def verify_split(name, manifest):
    folder = CAPTURES[name]
    data = {k: read_rows(folder / (k + ".jsonl")) for k in VIEWS}
    report = json.loads((folder / "report.json").read_bytes())
    ids = set(data["source"])
    require(len(ids) == (44 if name == "holdout" else 124), "split size")
    require(all(set(t) == ids for t in data.values()), "unmatched cases")
    for case in ids:
        mapping(data, case)
    require(Counter(k for p in report["pairs"] for k in p["cases"]) == Counter(ids), "pair coverage")
    require(len(report["pairs"]) * 2 == len(ids), "pair count")
    for p in report["pairs"]:
        require(len(p["cases"]) == 2, "pair size")
        verify_counts(data, p["cases"], p)
        for i, case in enumerate(p["cases"]):
            r = data["source"][case]
            require(p["family"] == r["family"], "pair family mismatch")
            if name == "development":
                require(sha256(r["input"]["observation"].encode()).hexdigest() == p["page_sha256"][i], case)
            else:
                require(r["meta"] == {"pair": p["id"], "control": p["control"]}, case)
    families = {r["family"] for r in data["source"].values()}
    require(set(report["families"]) == families, "family coverage mismatch")
    results = {"checked_pair_reports": len(report["pairs"]), "verified_action_mappings": len(ids),
               "family_scores": {}}
    for family in sorted(families):
        subset = {k for k in ids if data["source"][k]["family"] == family}
        results["family_scores"][family] = verify_counts(data, subset, report["families"][family])
    if name == "development":
        for file, expected in manifest["files"].items():
            require(digest(folder / file) == expected, f"development capture changed in {file}")
        results["all"] = verify_counts(data, ids, report)
        for expected, p in zip(manifest["pairs"], report["pairs"]):
            require(expected == {"pair": p["id"], "cases": p["cases"], "family": p["family"],
                                 "page_sha256": p["page_sha256"]}, "development pair changed")
    else:
        for label, value in (("probes", False), ("controls", True), ("all", None)):
            subset = {k for k in ids if value is None or data["source"][k]["meta"]["control"] is value}
            results[label] = verify_counts(data, subset, report["counts"][label])
        results["telemetry"] = check_telemetry(data["aerobrowse"], report["pairs"])
        inventory = manifest["inventory"]
        require(inventory["policy_sha256"] == report["policy_sha256"] == PINS["policy"], "policy reference")
        require(manifest["sealed"] == report["sealed"], "held-out timestamp")
        worlds = read_rows(folder / "worlds.jsonl")
        require(ids == set(worlds) and list(worlds) == [r["case"] for r in inventory["records"]], "world order")
        for entry in inventory["records"]:
            case = entry["case"]
            world = worlds[case]
            require(sha256(compact(world).encode()).hexdigest() == entry["record_sha256"], case)
            require(sha256(world["input"]["observation"].encode()).hexdigest() == entry["source_sha256"], case)
            require(all(world[k] == entry[k] for k in ("case", "pair", "control", "family")), case)
            source = data["source"][case]
            require(all(world[k] == source[k] for k in ("case", "family", "correct", "input")), case)
            require(source["meta"] == {"pair": world["pair"], "control": world["control"]}, case)
            require([k for k, b in world["outcomes"].items() if b["meets_goal"]] == [world["correct"]], case)
    results["jsonl_sha256"] = {key: digest(folder / (key + ".jsonl")) for key in VIEWS}
    return results, data["source"]


def check_telemetry(rows, pairs):
    changes = Counter()
    for pair in pairs:
        left, right = [rows[k]["input"]["observation"] for k in pair["cases"]]
        require(all(left[k] == right[k] for k in TELEMETRY), f"telemetry cue in {pair['id']}")
        require(set(left) == set(right) == {*TELEMETRY, "actions", "markdown"}, "unexpected pruner field")
        keys = [k for k in sorted(left) if left[k] != right[k]]
        changes[", ".join(keys) or "none"] += 1
    reduced = {}
    for key, row in rows.items():
        visible = row["input"]
        stripped = {k: v for k, v in visible["observation"].items() if k not in TELEMETRY}
        reduced[key] = {**row, "input": {**visible, "observation": stripped}}
    require(inspect_rows(rows, rows.keys()) == inspect_rows(reduced, rows.keys()), "telemetry affects grouping")
    return {"fields_tested": list(TELEMETRY), "sibling_differences": 0, "pair_count": len(pairs),
            "changed_observation_fields_by_pair": dict(changes), "same_score_and_conflicts_after_removal": True}


def check_original(path):
    files = json.loads(path.read_bytes())
    workspace = ROOT.parents[1]
    names = set()
    for item in files:
        target = (workspace / item["path"].replace("\\", "/")).resolve()
        require(target.is_relative_to(ROOT.parent) and not target.is_relative_to(ROOT), "baseline location")
        require(digest(target) == item["sha256"].lower(), f"v0.1.0 changed at {target.name}")
        names.add(target)
    original = ROOT.parent / "blindspot"
    require(len(names) == len(files) == 47, "incomplete baseline manifest")
    require({f.resolve() for f in original.rglob("*") if f.is_file()} ==
            {f for f in names if f.is_relative_to(original)}, "baseline file inventory changed")
    for key in VIEWS:
        filename = key + ".jsonl"
        require((original / "evidence/run" / filename).read_bytes() ==
                (CAPTURES["development"] / filename).read_bytes(), "copied development evidence differs")
    return {"status": "PASS", "files": len(names), "source_and_evidence": 44,
            "archive_wheel_and_checksums": 3, "identical_development_jsonl": 5}


def verify(baseline=None):
    manifests = {}
    for name, pin in PINS.items():
        path = LOCKS / (name + ".json")
        require(digest(path) == pin, f"seal mismatch for {name}")
        manifests[name] = json.loads(path.read_bytes())
    for filename, pin in manifests["policy"]["code"].items():
        require(digest(ROOT / "blindspot" / filename) == pin, f"policy component changed in {filename}")
    require(digest(ROOT / "blindspot/workflows.py") == manifests["holdout"]["inventory"]["workflow_sha256"],
            "workflow source changed")
    development, dev = verify_split("development", manifests["development"])
    holdout, held = verify_split("holdout", manifests["holdout"])
    checks = {"case": lambda x: x["case"], "exact_task": lambda x: x["input"]["task"],
              "family_name": lambda x: x["family"], "source_bytes": lambda x: x["input"]["observation"]}
    overlap = {k: len(set(map(fn, dev.values())) & set(map(fn, held.values()))) for k, fn in checks.items()}
    require(not any(overlap.values()), "unexpected exact overlap")
    return {"status": "PASS", "scope": "Independent offline replay of frozen files, no live integrations",
            "manifest_sha256": PINS, "development": development, "holdout": holdout, "overlap": overlap,
            "original_release": check_original(baseline) if baseline else {"status": "NOT_REQUESTED"}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, help="also verify the original local workspace manifest")
    args = parser.parse_args()
    print(json.dumps(verify(args.baseline), indent=2, sort_keys=True))
