"""Content-locked prospective protocol. No held-out score is used to select a field."""
from __future__ import annotations

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from .core import canonical, validate
from .fixtures import scenarios

BASE = Path(__file__).resolve().parent
LOCKS = BASE / "locks"
POLICY_SHA = "cdf51149b8bf16b389dae3947472ab06f04f1449adf4532bb71bc15852fa6407"


def digest(data):
    return sha256(data).hexdigest()


def require(ok, reason):
    if not ok:
        raise ValueError("protocol check failed: " + reason)


def checked(path, expected):
    data = path.read_bytes()
    require(digest(data) == expected, f"{path.name} digest mismatch")
    return data


def development():
    policy = json.loads(checked(LOCKS / "policy.json", POLICY_SHA))
    for name, pin in policy["code"].items():
        checked(BASE / name, pin)
    manifest = json.loads(checked(LOCKS / "development.json", policy["development"]))
    actual, tasks = [], set()
    for family, spec, worlds in scenarios():
        actual.append({"family": family, "pair": spec.slug, "cases": [w.case for w in worlds],
                       "page_sha256": [digest(w.html.encode()) for w in worlds]})
        tasks.update(w.task for w in worlds)
    require(actual == manifest["pairs"] and len(actual) == 62, "development membership")
    return policy, manifest, tasks


def inventory(records):
    """Check assignment, state labels and possible leakage without running a representation."""
    _, dev, tasks = development()
    known = {h for p in dev["pairs"] for h in p["page_sha256"]}
    seen = {c for p in dev["pairs"] for c in p["cases"]}
    families = {p["family"] for p in dev["pairs"]}
    assignments, pair_names, changes = [], set(), {}
    sides = Counter()
    require(len(records) == 44, "expected a complete prospective sample")
    for i in range(0, len(records), 2):
        a, b = records[i:i+2]
        pair = a["pair"]
        require(pair not in pair_names and pair == b["pair"], "pair grouping")
        pair_names.add(pair)
        require(type(a["control"]) is bool and a["control"] == b["control"], "control assignment")
        require(a["family"] == b["family"] and a["family"] not in families, "family overlap")
        fields = sorted(k for k in set(a["input"]) | set(b["input"]) if k != "observation" and
                        (k not in b["input"] or k not in a["input"] or
                         canonical(a["input"][k]) != canonical(b["input"][k])))
        if a["control"]:
            changes[pair] = fields
        else:
            require(not fields and a["correct"] != b["correct"], "decision contract: " + pair)
            lengths = [len(x["input"]["observation"].encode()) for x in (a, b)]
            require(lengths[0] == lengths[1], "page length channel: " + pair)
            sides[[x["id"] for x in a["input"]["actions"]].index(a["correct"])] += 1
        for item in (a, b):
            validate({k: item[k] for k in ("case", "correct", "input", "family")})
            obs = item["input"]
            page = digest(obs["observation"].encode())
            require(page not in known and obs["task"] not in tasks, "development content overlap")
            require(item["case"] not in seen and item["case"] not in canonical(obs), "case leakage")
            seen.add(item["case"])
            ids = [x["id"] for x in obs["actions"]]
            require(len(ids) == 2 and set(ids) == set(item["outcomes"]), "missing counterfactuals")
            require([k for k in ids if item["outcomes"][k]["meets_goal"]] == [item["correct"]],
                    "no unique verified outcome")
            left, right = (item["outcomes"][k] for k in ids)
            require(left["before"] == right["before"], "inconsistent initial states")
            require(obs["history"] and obs["modalities"] == ["text"], "history or modality")
            assignments.append({"case": item["case"], "pair": pair, "family": item["family"],
                                "control": item["control"], "source_sha256": page,
                                "record_sha256": digest(canonical(item).encode())})
    require(len(changes) == 6, "expected six controls")
    return {"policy_sha256": POLICY_SHA, "workflow_sha256": digest((BASE / "workflows.py").read_bytes()),
            "records": assignments, "control_context_deltas": changes,
            "first_world_gold_positions": {str(k): v for k, v in sorted(sides.items())},
            "overlap": {"exact_task": 0, "source_bytes": 0, "family_name": 0, "case": 0},
            "screen": "Not supplied in these text decisions. No further tool or question allowed."}


def load_locked():
    from .seal import HOLDOUT_SHA
    from .workflows import records
    manifest = json.loads(checked(LOCKS / "holdout.json", HOLDOUT_SHA))
    locked = manifest["inventory"]
    checked(BASE / "workflows.py", locked["workflow_sha256"])
    rows = records()
    require(inventory(rows) == locked, "regenerated membership, context, state or label drift")
    return rows, manifest
