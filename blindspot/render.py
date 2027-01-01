"""Standalone reports. Only owned fixture source can enter the sandboxed previews."""
from html import escape
import json
from importlib.resources import files

from .suite import NAMES


def render_demo(report, datasets):
    template = files("blindspot").joinpath("report.html").read_text(encoding="utf-8")
    # Store the constant input envelope once per world. Reuse the source
    # observation for the preview, never reading a path or URL from a row.
    worlds = []
    for i, row in enumerate(datasets["labels"]):
        visible = {k: v for k, v in row["input"].items() if k != "observation"}
        obs = {k: rows[i]["input"]["observation"] for k, rows in datasets.items() if k != "supplemented"}
        worlds.append({"context": visible, "obs": obs, "correct": row["correct"]})
    payload = {"report": report, "worlds": worlds, "names": NAMES}
    text = json.dumps(payload, ensure_ascii=True, separators=(",", ":"), allow_nan=False)
    return template.replace("__BLINDSPOT_DATA__", text.replace("<", "\\u003c"))


def render_audit(findings):
    # Arbitrary JSONL stays inert text, including any HTML in observations.
    body = [_groups("Complete input", findings["result"])]
    if "probe" in findings:
        probe = findings["probe"]
        body.append(_groups("Diagnostic without " + probe["omitted"], probe["result"]))
    return """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>Blindspot | Decision audit</title><style>
*{box-sizing:border-box}body{max-width:980px;margin:4em auto;padding:0 5%;background:#101519;
color:#e5efed;font:16px/1.55 system-ui}h1,h2{letter-spacing:-.035em}section{border-top:1px solid #354049;
margin-top:2em}article{background:#1a2228;padding:1.2em;margin:1em 0;border-radius:12px}
pre{white-space:pre-wrap;overflow-wrap:anywhere;font:14px/1.6 monospace}strong{color:#81e6c3}
summary{cursor:pointer}li{overflow-wrap:anywhere}ul{display:grid;padding:0;gap:1em;
grid-template-columns:repeat(auto-fit,minmax(min(100%,240px),1fr));list-style:none}
li{padding:1em;background:#101519;border-radius:8px}</style>
<h1>Blindspot / Decision audit</h1><p>Empirical ceiling for one forced choice. No model was run.</p>
""" + "".join(body) + "</html>"


def _groups(title, result):
    parts = [f"<section><h2>{escape(title)}</h2><strong>{result['best']} / {result['total']}</strong>"
             f" weighted ceiling · {result['distinct']} distinct inputs · {result['conflict_count']} conflicts"]
    for i, group in enumerate(result["conflicts"], 1):
        parts.append(f"<article><b>Conflict {i}</b> · lost weight {group['lost']}<ul>")
        for m in group["members"]:
            parts.append(f"<li>{escape(m['case'])}<br>Correct ID <strong>{escape(m['correct'])}</strong>"
                         f"<br>Weight {m['weight']}</li>")
        parts.append("</ul><details open><summary>Shared agent input</summary><pre>" +
                     escape(group["input_json"]) + "</pre></details></article>")
    return "".join(parts) + "</section>"
