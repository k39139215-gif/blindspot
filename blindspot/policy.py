"""Frozen transforms. Only HTML is passed to the sensors, never cases or gold."""
from .adapters import FixtureReader


def observe(html, fields, pruner=None):
    reader = FixtureReader(html)
    restored = reader.project(fields)
    result = {"labels": reader.labels, "restored": restored, "source": html}
    if pruner is not None:
        payload = pruner.observe(html, [option["id"] for option in reader.labels])
        result["aerobrowse"] = payload
        result["supplemented"] = {"pruner": payload, "blindspot_projection": restored}
    return result
