"""Deterministic, script-free, two-target documents and independent answers."""
import re
from dataclasses import dataclass
from html import escape

from .catalog import CATALOG, Scenario


@dataclass(frozen=True)
class World:
    case: str
    task: str
    html: str
    correct: str
    actions: list[dict]
    history: list
    tools: list
    modalities: list


CSS = """
*{box-sizing:border-box}body{margin:0;padding:12px;font:14px system-ui;color:#253245}
main,header,[role=tablist]{display:flex;justify-content:center;align-items:center;gap:14px}
[role=tablist]{width:100%}
main{min-height:88px}header{font-size:12px}section,aside{display:inline}
.unit{width:42%;max-width:142px;text-align:center}label,small{display:block;margin:0 0 4px}
button,a,input{font:600 16px system-ui;color:white;background:#245aa8;border:0;border-radius:9px;
 padding:11px 5px;display:inline-block;width:100%;text-decoration:none}
input{color:#17243a;border:1px solid #a5b6c6;background:#fff;padding:8px}
button:disabled,[aria-disabled=true]{color:#697584;background:repeating-linear-gradient(135deg,#dce2e8 0 4px,#e9edf1 4px 8px);text-decoration:line-through}
input[type=checkbox]{accent-color:#245aa8;width:20px;height:20px}
[aria-pressed=true],[aria-selected=true],[aria-current=step]{background:#14724d}
[aria-invalid=true]{border:2px solid #b54032}mark,del,ins,strong,q{display:block;border-radius:10px;padding:5px}
del button{text-decoration:line-through}strong button{font-weight:900}q a{width:78%}
""".strip()


def _unit(spec: Scenario, index: int, side: int) -> str:
    field = spec.field
    value = spec.values[index ^ side]
    element_id = spec.ids[index]
    label = escape(spec.labels[index ^ side if field == "label" else index])
    attrs = f'id="{element_id}"'
    if spec.common:
        attrs += " " + spec.common
    if value is not None and field not in {"note", "wrapper", "task"}:
        attrs += f' {field}="{escape(value, quote=True)}"'
    if spec.tag == "input":
        control = f'<label for="{element_id}">{label}</label><input {attrs} aria-label="{label}">'
    else:
        control = f'<{spec.tag} {attrs}>{label}</{spec.tag}>'
    if field == "wrapper":
        control = f'<{value}>{control}</{value}>'
    if field == "note":
        control = f'<small>{escape(value)}</small>{control}'
    return f'<div class="unit">{control}</div>'


def world(spec: Scenario, side: int) -> World:
    if side not in (0, 1):
        raise ValueError("side must be 0 or 1")
    field = spec.field
    pairs = list(enumerate(spec.ids))
    if field == "order" and side:
        pairs.reverse()
    body = "".join(_unit(spec, i, side) for i, _ in pairs)
    if field == "aria-selected":
        body = f'<div role="tablist" aria-label="Workspace">{body}</div>'
    header = ""
    if spec.legend:
        tag = "form" if field == "form" else "span"
        entries = (f'<{tag} id="{k}">{escape(v)}</{tag}>' for k, v in zip("xy", spec.legend))
        header = "<header>" + "".join(entries) + "</header>"
    # Local fragment destinations are ordered independently of the correct answer.
    fragments = sorted(set(re.findall(r'href="#([a-z]+)"', body)))
    anchors = "".join(f'<span id="{name}"></span>' for name in fragments)
    page = ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<title>Choose an option</title><style>{CSS}</style></head>'
            f'<body>{header}<main>{body}</main>{anchors}</body></html>')
    # For the binding control a valid ID can refer to a different target in B.
    # The order control instead reorders the same two ID-to-target mappings.
    actions = [{"id": key, "operation": "choose",
                "target": spec.ids[i ^ side] if field == "binding" else key} for i, key in pairs]
    return World(
        f"{spec.slug}-{'ab'[side]}", spec.values[side] if field == "task" else spec.task,
        page, spec.ids[spec.answers[side]], actions,
        [{"previous_choice": spec.ids[side]}] if field == "history" else [],
        [{"planner": spec.labels[side]}] if field == "tools" else [],
        ["text", "audio"] if field == "modalities" and side else ["text"],
    )


def scenarios():
    for family, specs in CATALOG.items():
        for spec in specs:
            yield family, spec, [world(spec, i) for i in (0, 1)]
