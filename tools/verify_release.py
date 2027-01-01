"""Rebuild in a temporary checkout, install offline and exercise the public CLI."""
from __future__ import annotations

import argparse
from hashlib import sha256
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from distribution import sources, verify_wheel

ROOT = Path(__file__).resolve().parents[1]
PY = Path(sys.executable)


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def run(cwd, *command, expected=0, show=True):
    env = dict(os.environ, PIP_NO_INDEX="1", PIP_DISABLE_PIP_VERSION_CHECK="1",
               PIP_NO_CACHE_DIR="1", PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")
    env.setdefault("SOURCE_DATE_EPOCH", "1798675200")
    env.pop("PYTHONPATH", None)
    result = subprocess.run(command, cwd=cwd, env=env, capture_output=True, encoding="utf-8")
    display = " ".join(str(s) if not isinstance(s, Path) else s.name for s in command)
    print(f"[{result.returncode}] {display}", flush=True)
    if result.returncode != expected:
        raise RuntimeError(result.stdout + result.stderr)
    if show:
        print((result.stdout + result.stderr).strip())
    return result.stdout


def verify(tmp: Path, options):
    src, outside = tmp / "source", tmp / "empty"
    shutil.copytree(ROOT, src, ignore=shutil.ignore_patterns(
        "__pycache__", ".git", "*.egg-info", ".venv", "build", "dist", "blindspot-report"))
    outside.mkdir()
    print(f"Python {platform.python_version()} on {platform.system()}")
    print(f"Offline build with pip {version('pip')}, setuptools {version('setuptools')}, "
          f"SOURCE_DATE_EPOCH={os.environ.get('SOURCE_DATE_EPOCH', '1798675200')}")
    expected_files = sources(src)
    original = run(src, PY, "reference/blindspot.py", show=False)
    require(original.strip() == (src / 'evidence/reference.txt').read_text(encoding='utf-8').strip(),
            "reference seat example changed")
    print("Reference example matched the saved output. Labels 1/2, disabled restored 2/2.")
    run(src, PY, "-m", "unittest", "discover", "-s", "tests", "-v")
    run(src, PY, "-m", "blindspot", "demo", "--check")
    replay = json.loads(run(src, PY, "tools/independent_check.py", show=False))
    require(replay == json.loads((src / "evidence/v2/independent.json").read_bytes()), "independent replay drift")
    external = json.loads(run(src, PY, "tools/check_external.py", show=False))
    require(external == json.loads((src / "evidence/v2/external-check.json").read_bytes()), "external outcomes")
    print("Independent verification passed for", external["unique_branch_slots"], "external branch slots.")
    sensors = json.loads(run(src, PY, "tools/check_recordings.py", show=False))
    require(sensors == json.loads((src / "evidence/v2/recordings.json").read_bytes()), "component evidence drift")
    run(src, PY, "-m", "blindspot", "evaluate", "--check", "--out", "sealed")
    require({p.name for p in (src / "sealed").glob("*.jsonl")} ==
            {"source.jsonl", "labels.jsonl", "restored.jsonl", "worlds.jsonl"}, "incomplete offline split")
    for path in (src / "sealed").glob("*.jsonl"):
        require(path.read_bytes() == (src / "evidence/v2/holdout" / path.name).read_bytes(), path.name)
    if options.aerobrowse:
        run(src, PY, "-m", "blindspot", "demo", "--check", "--aerobrowse", "--out", "live")
        for name in ("labels", "restored", "source", "aerobrowse", "supplemented"):
            filename = name + ".jsonl"
            require((src / "live" / filename).read_bytes() == (src / "evidence/run" / filename).read_bytes(),
                    f"{filename} differs from the captured run. Review before updating evidence.")
        print("All five JSONL files matched the captured run byte for byte.")
        run(src, PY, "-m", "blindspot", "evaluate", "--check", "--aerobrowse", "--out", "live-held")
        locked = list((src / "evidence/v2/holdout").glob("*.jsonl"))
        require(len(locked) == 6 and all((src / "live-held" / p.name).read_bytes() == p.read_bytes()
                                       for p in locked), "sealed evidence drift")
        print("All six held-out JSONL files matched byte for byte.")
    wheels = tmp / "wheels"
    run(src, PY, "-m", "pip", "wheel", "--no-index", "--no-deps", "--no-build-isolation",
        "--wheel-dir", wheels, ".", show=False)
    wheel, = wheels.glob("*.whl")
    inventory = verify_wheel(wheel, expected_files)
    print(f"Wheel verified against {inventory['package_files']} package files, README, license, entry point "
          f"and all {inventory['record_hashes']} RECORD hashes.")
    with ZipFile(wheel) as z:
        assets = ["report.html", "lab.html", "mini.json", "locks/development.json", "locks/policy.json", "locks/holdout.json"]
        require(z.testzip() is None and all(z.read("blindspot/" + name) == (src / "blindspot" / name).read_bytes()
                                            for name in assets), "invalid wheel assets")
        print("Matched both HTML templates, external demo data and all three locked manifests in wheel.")
        meta, = [name for name in z.namelist() if name.endswith(".dist-info/METADATA")]
        require(b"\nRequires-Dist:" not in z.read(meta), "unexpected runtime dependencies")
    env = tmp / "venv"
    run(outside, PY, "-m", "venv", env, show=False)
    scripts = env / ("Scripts" if os.name == "nt" else "bin")
    suffix = ".exe" if os.name == "nt" else ""
    cli = scripts / ("blindspot" + suffix)
    run(outside, scripts / ("python" + suffix), "-m", "pip", "install", "--no-index", "--no-deps",
        wheel, show=False)
    run(outside, scripts / ("python" + suffix), "-I", "-c",
        "import blindspot, sys; from pathlib import Path; "
        "assert Path(blindspot.__file__).resolve().is_relative_to(Path(sys.prefix).resolve())", show=False)
    run(outside, scripts / ("python" + suffix), "-m", "pip", "check")
    require(run(outside, cli, "--version").strip() == "0.2.0", "wrong package version")
    run(outside, cli, "demo", "--check")
    for name in ("index.html", "report.json", "labels.jsonl", "restored.jsonl", "source.jsonl"):
        require((outside / "blindspot-report" / name).read_bytes() ==
                (src / "blindspot-report" / name).read_bytes(), f"installed demo changed {name}")
    print("Installed wheel and clean source produced identical baseline reports.")
    run(outside, cli, "demo", "--aerobrowse", "--out", "absent", expected=2)
    require(not (outside / "absent").exists(), "unexpected output for missing adapter")
    before = src / "examples/seats.jsonl"
    after = src / "examples/seats-restored.jsonl"
    run(outside, cli, "audit", before, "--max-conflicts", "0", "--html", "witness.html", expected=1)
    require("seats-b" in (outside / "witness.html").read_text(encoding="utf-8"), "missing witness")
    run(outside, cli, "audit", after, "--max-conflicts", "0")
    run(outside, cli, "compare", before, after, "--fail-on-new")
    run(outside, cli, "compare", after, before, "--fail-on-new", expected=1)
    run(outside, cli, "compare", src / "evidence/run/aerobrowse.jsonl",
        src / "evidence/run/supplemented.jsonl", "--fail-on-new")
    result = json.loads(run(outside, cli, "audit", src / "examples/trace-ids.jsonl", "--probe",
                            "trace_id", "--json", show=False))
    require(result["result"]["best"] == 4 and result["probe"]["result"]["best"] == 3, "bad probe")
    print("Trace-ID probe reproduced 4/4 and 3/4.")
    run(outside, cli, "evaluate", "--check", "--out", "sealed")
    for path in (src / "sealed").iterdir():
        require(path.read_bytes() == (outside / "sealed" / path.name).read_bytes(), "wheel drift " + path.name)
    run(outside, cli, "explore")
    require((outside / "blindspot-explorer.html").read_bytes() ==
            (src / "evidence/v2/explorer.html").read_bytes(), "wheel explorer differs")
    run(outside, cli, "explore", "--before", before, "--after", after, "--out", "example.html")
    for split, mode, n in [("development", "labels", 50), ("holdout", "labels", 16), ("holdout", "restored", 5)]:
        dest = outside / (split + "-" + mode)
        run(outside, cli, "shrink", "--split", split, "--mode", mode, "--out", dest)
        require(len(json.loads((dest / "reductions.json").read_bytes())) == n, "reduction count")
    for kind in ("rust", "browser-use", "browser-use-declared", "playwright-component"):
        record = json.loads(run(outside, cli, "capture", kind, "--source", src / "evidence/run/source.jsonl",
                                "--replay", src / "evidence/v2/integrations", show=False))
        require(record["status"] == "REPLAYED" and record["metrics"]["captured"] == 124, kind)
        print(kind, record["metrics"]["score"])
    run(outside, cli, "capture", "playwright", "--source", src / "evidence/run/source.jsonl", expected=2)
    status = json.loads(run(outside, cli, "trials", show=False))
    require(status["status"] == "NOT_RUN" and not status["calls"] and status["measurements"] is None, "trial plan")
    plan = src / "evidence/v2/models/paired-plan.json"
    replay = json.loads(run(outside, cli, "verify-trials", plan, show=False))
    require(replay == json.loads((plan.parent / "replay.json").read_bytes()), "trial evidence drift")
    require(status["prompts"] == json.loads(plan.read_bytes())["prompts"], "changed prompts")
    print("Offline model plan NOT_RUN. No inference calls. Exact prompts and null measurements verified.")
    ext = src / "evidence/v2/external"
    run(outside, cli, "external", ext / "branches.txt", "--out", "external", show=False)
    for path in (ext / "run").iterdir():
        require(path.read_bytes() == (outside / "external" / path.name).read_bytes(), "external import drift")
    print("All 128 MiniWoB++ branches matched. Both JSONLs and report reproduced.")
    more = src / "evidence/v2/extension"
    run(outside, cli, "extension", more, "--out", "extension", "--check")
    for path in (more / "run").iterdir():
        require(path.read_bytes() == (outside / "extension" / path.name).read_bytes(), "extension file drift")
    print("Two matching 530-branch passes. Four new external JSONLs and report reproduced.")
    if options.wheels:
        options.wheels.mkdir(exist_ok=True, parents=True)
        shutil.copy2(wheel, options.wheels / wheel.name)
    print(f"Wheel SHA-256 {sha256(wheel.read_bytes()).hexdigest()}")
    print("PASS")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wheels", type=Path, help="keep the tested wheel in this directory")
    parser.add_argument("--aerobrowse", action="store_true", help="recapture the installed pruner")
    args = parser.parse_args()
    with TemporaryDirectory() as folder:
        verify(Path(folder), args)
