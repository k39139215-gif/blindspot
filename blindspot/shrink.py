"""Pair-preserving reduction for the two owned document grammars."""
from __future__ import annotations

import json
from pathlib import Path
import re
from xml.etree import ElementTree as ET

from .adapters import FixtureReader
from .core import canonical, score
from .fixtures import scenarios
from .protocol import development, digest, load_locked, require


# Atoms are removed symmetrically. Retain the card structure, button semantics,
# landmarks used by the oracle, and every piece of decision-bearing content.
RULES = {
    "doctype": r"<!doctype html>",
    "document": r"</?html(?: lang=\"en\")?>",
    "head": r"<head>.*?</head>",
    "body": r"</?body>",
    "main": r"</?main>",
    "classes": r' class="unit"',
    "default-button-type": r' type="button"',
    "header": r"</?header>",
    "paired-units": r"</?div>",
    "target-ids": r' id="[^"]+"',
    "control-label": r"<label\b.*?</label>",
    "sibling-cue": r"<(small|time|span)>[^<]*</\1>",
    "availability": r' disabled="[^"]*"',
}


def _semantic(page):
    """Independent XML walk. Ignore only non-decision shell and default type."""
    body = re.sub(r"<!doctype html>|<head>.*?</head>", "", page, flags=re.S)
    body = re.sub(r"<(meta|input) ([^>]+)>", r"<\1 \2 />", body)
    root = ET.fromstring("<fragment>" + body + "</fragment>")
    events = []

    def visit(node):
        transparent = node.tag in {"fragment", "html", "body", "header", "main"}
        if not transparent:
            attrs = dict(node.attrib)
            if node.tag == "div" and attrs.get("class") == "unit":
                del attrs["class"]
            if node.tag == "button" and attrs.get("type") == "button":
                del attrs["type"]
            events.append((node.tag, sorted(attrs.items()), node.text or ""))
        for child in node:
            visit(child)
            if child.tail:
                events.append(("tail", child.tail))
        if not transparent:
            events.append(("end", node.tag))
    visit(root)
    return events


def _evidence(rows, pages, fields, mode):
    visible = []
    for record, page in zip(rows, pages):
        reader = FixtureReader(page)
        state = reader.labels if mode == "labels" else reader.project(fields)
        visible.append({"case": record["case"], "correct": record["correct"],
                        "input": {**record["input"], "observation": state}})
    return visible


def shrink(rows, fields, mode="labels"):
    if mode not in {"labels", "restored"} or len(rows) != 2:
        raise ValueError("provide two owned worlds and a labels or restored sensor")
    original = [row["input"]["observation"] for row in rows]
    semantics = [_semantic(page) for page in original]
    witness = _evidence(rows, original, fields, mode)
    require(score(witness)["conflict_count"] == 1, "no contradiction under selected sensor")

    def admissible(pages):
        if len(pages[0].encode()) != len(pages[1].encode()):
            return False
        try:
            if [_semantic(page) for page in pages] != semantics:
                return False
            for row in rows:
                # A substring of shared CSS (e.g. border-b in border-box)
                # cannot tell worlds apart. A one-sided occurrence can.
                if pages[0].count(row["case"]) != pages[1].count(row["case"]):
                    return False
            return canonical(_evidence(rows, pages, fields, mode)) == canonical(witness)
        except (ValueError, ET.ParseError, KeyError, IndexError):
            return False

    require(admissible(original), "unbalanced source or leakage")
    pages = original
    reductions = []
    while True:
        for name, pattern in RULES.items():
            trial = [re.sub(pattern, "", p, flags=re.S) for p in pages]
            if trial != pages and admissible(trial):
                reductions.append(name)
                pages = trial
                break
        else:
            break
    return {"pair": rows[0]["pair"], "mode": mode, "witness": witness, "pages": pages,
            "bytes_before": sum(len(x.encode()) for x in original),
            "bytes_after": sum(len(x.encode()) for x in pages), "removed": reductions,
            "source_sha256": [digest(page.encode()) for page in original],
            "criterion": "No further single paired rule deletion retains the full sensor input and semantic tree."}


def candidates(cohort):
    if cohort == "holdout":
        records, _ = load_locked()
        for i in range(0, len(records), 2):
            if not records[i]["control"]:
                yield records[i:i+2]
    elif cohort == "development":
        for family, spec, worlds in scenarios():
            if family in {"Controls", "Hidden context"}:
                continue
            yield [{"case": w.case, "pair": spec.slug, "correct": w.correct,
                    "input": {"task": w.task, "actions": w.actions, "tools": w.tools,
                              "history": w.history, "modalities": w.modalities,
                              "observation": w.html}} for w in worlds]
    else:
        raise ValueError("unknown split")


def reductions(split, mode="labels", pair=None):
    policy, _, _ = development()
    for rows in candidates(split):
        if pair and rows[0]["pair"] != pair:
            continue
        inputs = _evidence(rows, [r["input"]["observation"] for r in rows], policy["fields"], mode)
        if score(inputs)["conflict_count"]:
            yield shrink(rows, policy["fields"], mode)


def command(args):
    items = list(reductions(args.split, args.mode, args.pair))
    if not items:
        raise ValueError("no eligible conflicting pair in this split and representation")
    folder = args.out
    folder.mkdir(parents=True, exist_ok=True)
    for item in items:
        path = folder / item["pair"]
        path.mkdir(exist_ok=True)
        for i, page in enumerate(item["pages"]):
            (path / f"world-{i+1}.html").write_bytes(page.encode())
        (path / "witness.jsonl").write_bytes("".join(canonical(r) + "\n" for r in item["witness"]).encode())
    (folder / "reductions.json").write_bytes((json.dumps(items, indent=2) + "\n").encode())
    print(f"{len(items)} {args.split} pairs | {args.mode} | "
          f"{sum(x['bytes_before'] for x in items)} -> {sum(x['bytes_after'] for x in items)} HTML bytes")
    return 0


def register(commands):
    cmd = commands.add_parser("shrink", help="reduce owned conflicting HTML pairs preserving exact sensor input")
    cmd.add_argument("--split", choices=("development", "holdout"), default="development")
    cmd.add_argument("--mode", choices=("labels", "restored"), default="labels")
    cmd.add_argument("--pair", help="one eligible pair slug, for example seats")
    cmd.add_argument("--out", type=Path, default=Path("blindspot-repros"))
    cmd.set_defaults(run=command)
