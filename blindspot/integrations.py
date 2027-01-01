"""Version-pinned, optional development-set observers. No browser launch or network I/O."""
from __future__ import annotations

import ast
import hashlib
from importlib import metadata
import inspect
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET

from .compare import compare
from .core import canonical, score, summary


DEV_HASH = "e5c4f23a3d4bb5554226a34e12be05c77719cf9b76183da1131a595174ceb7be"
RUST_HASH = "167d2e05978586f7e9968b5916b3e3fc72c75e71bc19452d63cb45ee602dfd5d"
LOCK_HASH = "842983ca26962d04b0c1bdef6bb5d3edffec9ca8c509074189346eeceda49690"
BU_HASH = "047a7f7ba0c1eb04e2f42abc92b147a058ec4c2119b6743dbaf3186d819b2236"
BU_DEPS = {"markdownify": "1.2.3", "beautifulsoup4": "4.14.3", "soupsieve": "2.8.3",
           "six": "1.17.0", "typing-extensions": "4.15.0"}
PW = "1.62.0"
CHROMIUM = "151.0.7922.34"
PW_BUNDLE = "3258d1cf334c6afc95f22aa9c292436cb976b391e0437f1359c83b84f0cb9d66"
PINS = {
    "playwright-component": {"component": "playwright-core InjectedScript.ariaSnapshot (in-app fixture DOM)",
                             "version": PW, "bundle_sha256": PW_BUNDLE,
                             "contract": "default ARIA YAML, boxes off, fixture answer IDs supplied separately"},
    "rust": {"component": "AeroBrowse Rust SemanticPruner::prune(html, empty_base_url)",
             "version": "0.2.0", "revision": "7cf2888cba0e82c3964475939b78fb93861052e8",
             "source_lf_sha256": RUST_HASH, "cargo_lock_lf_sha256": LOCK_HASH,
             "contract": "full PrunedResult with action numbers bound by document order"},
    "browser-use": {"component": "Browser Use convert_html_to_markdown (isolated source functions)",
                    "version": "0.13.8", "revision": "2e32d260341fae39c80bc8529ec174bad91e7672",
                    "source_lf_sha256": BU_HASH, "dependency_pins": BU_DEPS,
                    "upstream_markdownify_requirement": "1.2.2",
                    "contract": "entire conversion tuple, fixture answer IDs supplied separately"},
    "playwright": {"component": "Playwright async Locator.aria_snapshot", "version": PW,
                   "chromium": CHROMIUM, "contract": "default ARIA YAML, fixture answer IDs supplied separately"},
}
PINS["browser-use-declared"] = {**PINS["browser-use"],
                               "dependency_pins": {**BU_DEPS, "markdownify": "1.2.2"}}


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _pinned(path: Path, expected: str) -> bytes:
    data = path.read_bytes()
    if _sha(data.replace(b"\r\n", b"\n")) != expected:
        raise ValueError(f"{path.name} does not match the pinned SHA-256. Capture aborted.")
    return data


def _development(path: Path) -> list[dict]:
    # These integrations intentionally accept only the frozen owned documents.
    data = _pinned(path, DEV_HASH)
    rows = [json.loads(line) for line in data.splitlines()]
    if len(rows) != 124:
        raise ValueError("incomplete development split")
    for row in rows:
        _targets(row)
    return rows


def _targets(row):
    """Independent target parser for the frozen, restricted, static fixture dialect."""
    html = row["input"]["observation"].removeprefix("<!doctype html>")
    root = ET.fromstring(re.sub(r"<(meta|input) ([^>]+)>", r"<\1 \2 />", html))
    controls = [node for node in root.iter() if node.tag in {"button", "a", "input"}]
    ids = [node.get("id") for node in controls]
    actions = row["input"]["actions"]
    if (len(ids) != 2 or len(set(ids)) != 2 or None in ids
            or sorted(ids) != sorted(a["target"] for a in actions)
            or any(a["operation"] != "choose" for a in actions)):
        raise ValueError("fixture action binding mismatch")
    return controls


def _rust_parity(row, payload):
    nodes = _targets(row)
    expected = []
    for number, node in enumerate(nodes, 1):
        expected.append({"id": number, "tag": node.tag, "input_type": node.get("type"),
                         "href": node.get("href"), "label": node.text or node.get("aria-label")})
    if (not isinstance(payload, dict) or set(payload) != {"actions", "original_chars", "pruned_chars",
            "title", "markdown", "reduction_pct"} or canonical(payload["actions"]) != canonical(expected)
            or payload["original_chars"] != len(row["input"]["observation"].encode())
            or not isinstance(payload["markdown"], str)
            or payload["pruned_chars"] != len(payload["markdown"].encode())):
        raise ValueError("Rust pruner result failed action or byte-length parity")


def _validate_payload(kind, row, obs):
    if kind == "rust":
        _rust_parity(row, obs)
    elif kind in {"browser-use", "browser-use-declared"}:
        if (not isinstance(obs, list) or len(obs) != 3 or not isinstance(obs[0], str)
                or not all(type(n) is int and n >= 0 for n in obs[1:])
                or len(obs[0]) != obs[1] - obs[2]):
            raise ValueError("invalid Browser Use converter return tuple")
    elif kind in {"playwright", "playwright-component"}:
        if not isinstance(obs, str) or not obs.strip():
            raise ValueError("empty Playwright snapshot")
    else:
        raise ValueError("unsupported observer")


def _observations(kind, rows, payloads):
    if len(payloads) != len(rows):
        raise ValueError("observer did not return one result per page")
    observed = []
    for row, payload in zip(rows, payloads):
        _validate_payload(kind, row, payload)
        observed.append({**row, "input": {**row["input"], "observation": payload}})
    return observed


def _metrics(kind, rows, observed):
    if len(rows) != len(observed):
        raise ValueError("incomplete capture")
    for row, sample in zip(rows, observed):
        if row["case"] != sample["case"] or row["family"] != sample["family"]:
            raise ValueError("case identity, order or family changed")
        _validate_payload(kind, row, sample["input"]["observation"])
    checks = compare(rows, observed)  # includes weights, correct IDs and all non-observation inputs
    return {
        "scope": "development only", "expected": len(rows), "captured": len(observed),
        "excluded": 0, "split_lf_sha256": DEV_HASH, "pin": PINS[kind],
        "parity": {"action_bindings_and_envelope": len(observed),
                   "native_numeric_action_maps": len(observed) if kind == "rust" else None,
                   "screenshots": 0, "additional_tools_available": [],
                   "history_rows": sum(bool(x["input"]["history"]) for x in observed),
                   "tool_observation_rows": sum(bool(x["input"]["tools"]) for x in observed)},
        "score": checks["after"],
        "vs_source": {k: checks[k] for k in ("new_pairs", "resolved_pairs", "persistent_pairs")},
        "families": {family: summary(score(r for r in observed if r["family"] == family))
                     for family in sorted({r["family"] for r in rows})},
    }


def _save(kind, rows, payloads, directory: Path, provenance):
    observed = _observations(kind, rows, payloads)
    metrics = _metrics(kind, rows, observed)
    raw = "".join(canonical(r) + "\n" for r in observed).encode()
    info = {"status": "CAPTURED", "adapter": kind, "metrics": metrics,
            "capture_lf_sha256": _sha(raw), "provenance": {
                "python": platform.python_version(), "platform": platform.system(), **provenance}}
    directory.mkdir(parents=True, exist_ok=True)
    files = [directory / (kind + ext) for ext in (".jsonl", ".json")]
    if any(p.exists() for p in files):
        raise ValueError("capture exists. Choose an unused output directory")
    files[0].write_bytes(raw)
    files[1].write_bytes((json.dumps(info, indent=2, ensure_ascii=True) + "\n").encode())
    return info


def replay(kind, rows, directory: Path):
    """Rescore a recording. This checks internal consistency, not its origin."""
    info = json.loads((directory / (kind + ".json")).read_text(encoding="utf-8"))
    if (not isinstance(info, dict) or info.get("adapter") != kind or info.get("status") != "CAPTURED"
            or not isinstance(info.get("provenance"), dict)):
        raise ValueError("expected a completed capture manifest")
    data = _pinned(directory / (kind + ".jsonl"), info.get("capture_lf_sha256"))
    observed = [json.loads(line) for line in data.splitlines()]
    if data.replace(b"\r\n", b"\n") != "".join(canonical(r) + "\n" for r in observed).encode():
        raise ValueError("noncanonical or ambiguous captured JSONL")
    if any(not isinstance(r, dict) or not isinstance(r.get("input"), dict)
           or "observation" not in r["input"] or set(r) != {"case", "family", "input", "correct"}
           for r in observed):
        raise ValueError("capture is missing a required field")
    if _metrics(kind, rows, observed) != info.get("metrics"):
        raise ValueError("capture metrics or observer pins disagree with replay")
    return {**info, "status": "REPLAYED"}


_CARGO = '''[package]
name = "blindspot-rust-capture"
version = "0.1.0"
edition = "2021"

[dependencies]
scraper = "=0.19.1"
ego-tree = "=0.6.3"
serde = { version = "=1.0.228", features = ["derive"] }
serde_json = "=1.0.157"
'''
_HARNESS = '''mod pruner;
use std::io::{self, BufRead};
fn main() {
    for line in io::stdin().lock().lines() {
        let html: String = serde_json::from_str(&line.unwrap()).unwrap();
        let result = pruner::SemanticPruner::prune(&html, "");
        println!("{}", serde_json::to_string(&result).unwrap());
    }
}
'''


def _run(command, work, data=None):
    try:
        result = subprocess.run(command, cwd=work, input=data, capture_output=True, timeout=600,
                                env={**os.environ, "CARGO_NET_OFFLINE": "true"})
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("offline Rust harness timed out") from exc
    if result.returncode:
        raise RuntimeError(result.stderr.decode(errors="replace")[-1400:])
    return result.stdout


def _rust(checkout, lock, rows):
    src = _pinned(checkout / "rust_core/src/pruner.rs", RUST_HASH)
    lockfile = _pinned(lock, LOCK_HASH)
    with tempfile.TemporaryDirectory(prefix="blindspot-rust-") as tmp:
        work = Path(tmp)
        (work / "src").mkdir()
        (work / "src/pruner.rs").write_bytes(src)
        (work / "src/main.rs").write_bytes(_HARNESS.encode())
        (work / "Cargo.lock").write_bytes(lockfile)
        (work / "Cargo.toml").write_bytes(_CARGO.encode())
        rustc = _run(["rustc", "--version"], work).decode().strip()
        cargo = _run(["cargo", "--version"], work).decode().strip()
        _run(["cargo", "build", "--offline", "--locked", "--jobs", "2", "--target-dir", "target"], work)
        binary = work / "target/debug" / ("blindspot-rust-capture" + (".exe" if os.name == "nt" else ""))
        sources = "".join(json.dumps(r["input"]["observation"]) + "\n" for r in rows).encode()
        output = _run([str(binary)], work, sources)
        repeat = _run([str(binary)], work, sources)
        if output != repeat:
            raise ValueError("nondeterministic Rust pruner output")
        results = [json.loads(line) for line in output.splitlines()]
        return results, {"source_sha256": _sha(src), "cargo": cargo, "rustc": rustc,
                         "binary_sha256": _sha(binary.read_bytes()), "harness_sha256": _sha(_HARNESS.encode()),
                         "repeat_identical": True, "runs": 2, "browser_launched": False}


def _browser_use(checkout, rows, kind="browser-use"):
    """Load only the two upstream pure functions from a byte-pinned module.

    The rest of this module imports optional CDP and browser-session dependencies.
    No functions are rewritten. Never evaluate an unpinned checkout.
    """
    source = _pinned(checkout / "browser_use/dom/markdown_extractor.py", BU_HASH)
    try:
        versions = {name: metadata.version(name) for name in BU_DEPS}
    except metadata.PackageNotFoundError as exc:
        raise ValueError(f"optional converter dependency unavailable: {exc.name}") from exc
    pins = PINS[kind]["dependency_pins"]
    if versions != pins:
        raise ValueError(f"converter dependency pins differ: expected {pins}")
    names = {"convert_html_to_markdown", "_preprocess_markdown_content"}
    functions = [fn for fn in ast.parse(source).body if isinstance(fn, ast.FunctionDef) and fn.name in names]
    if len(functions) != 2:
        raise ValueError("missing pinned Browser Use converter function")
    namespace = {"re": re, "json": json}
    module = ast.Module(body=functions, type_ignores=[])
    exec(compile(module, "browser_use/dom/markdown_extractor.py", "exec"), namespace)
    convert = namespace["convert_html_to_markdown"]

    def capture():
        return [list(convert(row["input"]["observation"], extract_images=False)) for row in rows]

    values = capture()
    if values != capture():
        raise ValueError("nondeterministic Browser Use converter output")
    return values, {"source_sha256": _sha(source), "functions": sorted(names), "extract_images": False,
                    "repeat_identical": True, "runs": 2, "browser_launched": False,
                    "upstream_dependency_match": pins["markdownify"] == "1.2.2", "full_package_imported": False,
                    "limits": "Pure converter on fixture HTML only. No Browser Use DOM service or agent session."}


def _playwright_pin():
    try:
        from playwright.async_api import Locator
        if metadata.version("playwright") != PW or not inspect.iscoroutinefunction(Locator.aria_snapshot):
            raise ValueError(f"Playwright {PW} async aria_snapshot required")
        return Locator
    except (ImportError, AttributeError, metadata.PackageNotFoundError) as exc:
        raise ValueError(f"Playwright {PW} async aria_snapshot unavailable") from exc


async def _aria(locator, row):
    """An application supplies an already authorized, loaded HTML locator."""
    if not isinstance(locator, _playwright_pin()):
        raise ValueError("an existing Playwright async Locator is required")
    browser = locator.page.context.browser
    if not browser or browser.browser_type.name != "chromium" or browser.version != CHROMIUM:
        raise ValueError(f"expected Chromium {CHROMIUM}")
    expected_ids = [x.get("id") for x in _targets(row)]
    # Compare a detached, parsed copy against the entire live static document,
    # including anonymous text nodes. Never navigate or mutate the live page.
    probe = """(el, source) => {
        const root = new DOMParser().parseFromString(source, 'text/html').documentElement;
        if (el !== el.ownerDocument.documentElement || !root.isEqualNode(el)) return null;
        return [...el.querySelectorAll('button,a,input')].map(e => e.id);
    }"""
    async def verify():
        if await locator.evaluate(probe, row["input"]["observation"], timeout=5000) != expected_ids:
            raise ValueError("live document differs from the owned fixture")

    await verify()
    yaml = await locator.aria_snapshot(mode="default", boxes=False, timeout=5000)
    await verify()
    return yaml


async def export_playwright(source: Path, locators, out: Path):
    """Capture from a mapping keyed by fixture HTML SHA-256. Caller owns all sessions."""
    rows = _development(source)
    digests = [_sha(row["input"]["observation"].encode()) for row in rows]
    if set(locators) != set(digests):
        raise ValueError("the locator mapping must cover every distinct fixture exactly")
    values = [await _aria(locators[digest], row) for row, digest in zip(rows, digests)]
    return _save("playwright", rows, values, out, {"browser_launched_by_adapter": False,
                 "runs": 1, "mode": "default", "boxes": False, "document_checks_per_row": 2})


def capture(args):
    rows = _development(args.source)
    if args.replay:
        if args.checkout or args.out or args.recording:
            raise ValueError("--replay does not accept --checkout or --out")
        info = replay(args.kind, rows, args.replay)
    elif args.kind == "playwright-component":
        from .aria import stage, ingest
        if not args.out or args.checkout:
            raise ValueError("use --out with an optional --recording from the fixture page")
        info = ingest(rows, args.recording, args.out) if args.recording else stage(rows, args.out)
    elif args.recording:
        raise ValueError("--recording is only for playwright-component")
    elif args.kind == "playwright":
        try:
            _playwright_pin()
        except ValueError as exc:
            raise ValueError(f"NOT_RUN. {exc}") from exc
        raise ValueError("NOT_RUN. Use export_playwright with authorized existing fixture locators, then --replay")
    else:
        if not args.checkout or not args.out:
            raise ValueError("capture requires --checkout and --out")
        if args.kind == "rust":
            values, provenance = _rust(args.checkout, args.cargo_lock, rows)
        else:
            values, provenance = _browser_use(args.checkout, rows, args.kind)
        info = _save(args.kind, rows, values, args.out, provenance)
    print(json.dumps(info, indent=2, ensure_ascii=True))
    return 0


def register(commands):
    parser = commands.add_parser("capture", help="run an optional pinned observer or replay its development data")
    parser.add_argument("kind", choices=tuple(PINS))
    parser.add_argument("--source", type=Path, default=Path("evidence/run/source.jsonl"))
    parser.add_argument("--checkout", type=Path, help="read-only path to a pinned upstream checkout")
    parser.add_argument("--recording", type=Path, help="import a local Playwright component result")
    parser.add_argument("--out", type=Path, help="new capture directory")
    parser.add_argument("--replay", type=Path, help="rescore an existing recording without importing the adapter")
    parser.add_argument("--cargo-lock", type=Path, default=Path("evidence/v2/integrations/Cargo.lock.txt"))
    parser.set_defaults(run=capture)
