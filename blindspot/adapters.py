"""Adapters operate on page source only. No access to answers or case names."""
from __future__ import annotations

import hashlib
import inspect
from html.parser import HTMLParser
from importlib import metadata
from pathlib import Path


class FixtureReader(HTMLParser):
    """Restricted to the owned static markup. This is not an accessibility tree."""

    def __init__(self, html: str):
        super().__init__()
        self.labels = []
        self.signals = []
        self.refs = {}
        self.stack = []
        self.note = None
        self.feed(html)
        self.close()
        if len(self.labels) != 2 or len({x["id"] for x in self.labels}) != 2:
            raise ValueError("expected two distinct fixture targets")

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        if tag == "div":
            self.note = None
        if tag in {"button", "input", "a"}:
            label = attr.get("aria-label", "") if tag == "input" else ""
            self.labels.append({"id": attr.pop("id"), "label": label})
            fields = {}
            for key, value in attr.items():
                if key in {"checked", "disabled", "readonly", "multiple", "required"}:
                    fields[key] = True
                elif key in {"aria-describedby", "aria-labelledby", "aria-controls", "form"}:
                    fields[key] = {"id": value, "text": self.refs[value]}
                else:
                    fields[key] = value
            if self.note is not None:
                fields["note"] = self.note
            if self.stack[-1][0] != "div":
                fields["wrapper"] = self.stack[-1][0]
            self.signals.append(fields)
        if tag not in {"input", "meta"}:
            self.stack.append((tag, attr))

    def handle_data(self, data):
        if not self.stack:
            return
        tag, attrs = self.stack[-1]
        if tag in {"a", "button"}:
            self.labels[-1]["label"] += data
        elif tag == "small":
            self.note = data
        elif tag in {"span", "form"} and "id" in attrs:
            self.refs[attrs["id"]] = data

    def handle_endtag(self, tag):
        if self.stack.pop()[0] != tag:
            raise ValueError("unexpected fixture structure")

    def project(self, fields):
        items = []
        for label, state in zip(self.labels, self.signals):
            keep = {k: state[k] for k in fields if k in state}
            if "disabled" in fields and "disabled" in self.available:
                keep["disabled"] = state.get("disabled", False)
            items.append({**label, **keep})
        return items

    @property
    def available(self):
        return set().union(*(s.keys() for s in self.signals))


class AeroPruner:
    """Read-only optional adapter for the locally installed Python component."""

    def __init__(self):
        try:
            import aerobrowse
            from aerobrowse import SemanticPruner
            self.pruner = SemanticPruner()
            source = Path(inspect.getfile(SemanticPruner))
            self.info = {
                "component": "aerobrowse.SemanticPruner.prune(html)",
                "module_version": str(getattr(aerobrowse, "__version__", "unspecified")),
                "distribution_version": metadata.version("aerobrowse"),
                "beautifulsoup4": metadata.version("beautifulsoup4"),
                "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                "scope": "Unmodified static Python pruner output including telemetry. No browser session.",
            }
        except ImportError as exc:
            raise RuntimeError("AeroBrowse with SemanticPruner is required for --aerobrowse. "
                               "Run the default demo for offline baselines.") from exc
        pin = ("0.2.0", "0.1.0", "4.14.3",
               "7026493d1bc43f6164ffa9ca9b45c7421336a82b67da4d4bffa2b0eede365a36")
        if tuple(self.info[key] for key in ("module_version", "distribution_version",
                                            "beautifulsoup4", "source_sha256")) != pin:
            raise RuntimeError("AeroBrowse pruner pin differs from v0.1 capture. No substitution allowed.")

    def observe(self, html: str, ids: list[str]) -> dict:
        payload = self.pruner.prune(html)
        actions = payload.get("actions", [])
        if ([a.get("id_attr") for a in actions] != ids
                or any(type(a.get("id")) is not int for a in actions)
                or len({a["id"] for a in actions}) != len(ids)):
            raise ValueError("AeroBrowse returned unmappable action IDs. Comparison stopped.")
        return payload
