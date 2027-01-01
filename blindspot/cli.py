"""Offline console entry point."""
import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .compare import comparison
from .core import describe, probe, read_rows, score
from .suite import demo


def audit(args):
    if args.probe is not None and not args.probe.strip():
        raise ValueError("--probe needs a nonempty field name")
    rows = read_rows(args.file)
    result = score(rows)
    findings = {"schema": 1, "scope": "empirical forced choice", "result": result}
    if args.probe:
        findings["probe"] = {"omitted": args.probe, "result": probe(rows, args.probe)}
    if args.html:
        from .render import render_audit
        if args.file.resolve() == args.html.resolve() or (args.html.exists() and args.html.samefile(args.file)):
            raise ValueError("choose a different path for --html and the input")
        args.html.parent.mkdir(parents=True, exist_ok=True)
        args.html.write_bytes(render_audit(findings).encode())
    if args.json:
        print(json.dumps(findings, indent=2, allow_nan=False))
    else:
        print("Blindspot | one forced choice | sample ceiling")
        print(describe("Complete input", result))
        for conflict in result["conflicts"][:args.limit]:
            a = conflict["members"][0]
            b = next(m for m in conflict["members"] if m["correct"] != a["correct"])
            print(f"  {a['case']!r} -> {a['correct']!r} vs {b['case']!r} -> {b['correct']!r}"
                  f"   lost weight {conflict['lost']}")
        if args.probe:
            print(describe(f"Omitting {args.probe!r}", findings["probe"]["result"]))
            print("Diagnostic only. Check whether this field is a meaningful signal or a leak.")
    return int(args.max_conflicts is not None and result["conflict_count"] > args.max_conflicts)


def natural(value):
    value = int(value)
    if value < 0:
        raise argparse.ArgumentTypeError("expected a nonnegative integer")
    return value


def main(argv=None):
    parser = argparse.ArgumentParser(prog="blindspot", description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    from . import evaluation, extension, external, integrations, lab, models, shrink, trial_replay
    lab.register(commands)
    external.register(commands)
    extension.register(commands)
    integrations.register(commands)
    models.register(commands)
    trial_replay.register(commands)
    evaluation.register(commands)
    shrink.register(commands)
    sample = commands.add_parser("demo", help="rebuild the fixture suite and offline comparison")
    sample.add_argument("--out", type=Path, default=Path("blindspot-report"))
    sample.add_argument("--aerobrowse", action="store_true", help="also run the installed Python SemanticPruner")
    sample.add_argument("--check", action="store_true", help="fail on a fixture regression")
    sample.set_defaults(run=demo)
    change = commands.add_parser("compare", help="check a replacement observation on matched decisions")
    change.add_argument("before", type=Path)
    change.add_argument("after", type=Path)
    change.add_argument("--json", action="store_true", help="write comparison JSON to stdout")
    change.add_argument("--fail-on-new", action="store_true", help="exit 1 for any new contradictory pair")
    change.set_defaults(run=comparison)
    analyze = commands.add_parser("audit", help="score complete decision records")
    analyze.add_argument("file", type=Path)
    analyze.add_argument("--json", action="store_true", help="write a JSON report to stdout")
    analyze.add_argument("--html", type=Path, help="save a standalone witness report")
    analyze.add_argument("--probe", metavar="FIELD", help="also score without one extra input field")
    analyze.add_argument("--limit", type=natural, default=4, help="maximum terminal witnesses")
    analyze.add_argument("--max-conflicts", type=natural, help="exit 1 above this group count")
    analyze.set_defaults(run=audit)
    args = parser.parse_args(argv)
    try:
        return args.run(args)
    except (OSError, ValueError, RuntimeError, RecursionError) as exc:
        print(f"blindspot: {exc}", file=sys.stderr)
        return 2
