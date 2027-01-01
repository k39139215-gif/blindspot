"""Local stateful workflow fixtures. No policy, scorer or adapter dependencies.

The functions open_decision(), execute() and meets_goal() separate the app,
its possible side effects and the outcome oracle. A pair is the unit of study.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
from html import escape


@dataclass(frozen=True)
class Stage:
    name: str
    task: str
    labels: tuple[str, str]
    offers: tuple[dict, dict]
    display: str


# Offer order is deliberate. Neither the first option nor the first page of a
# pair always satisfies the goal. Prices are integer USD cents in these apps.
APPS = {
    "Parcel dispatch": (
        Stage("pack", "Pack the order without exceeding the carton rating.", ("Elm", "Oak"),
              ({"capacity_kg": 6}, {"capacity_kg": 9}), "disabled"),
        Stage("frank", "Buy postage covering the destination zone.", ("Lark", "Swift"),
              ({"zone": "SE", "fee": 350}, {"zone": "DK", "fee": 350}), "title"),
        Stage("book", "Book a courier arriving by the promised hour.", ("Pine", "Cedar"),
              ({"arrival_hour": 19, "fee": 400}, {"arrival_hour": 16, "fee": 1100}), "small"),
        Stage("release", "Release the parcel without breaking the cold chain.", ("Dock N", "Dock S"),
              ({"delay_min": 12}, {"delay_min": 32}), "span"),
    ),
    "Editorial revision": (
        Stage("merge", "Merge the patch based on the current manuscript revision.", ("Patch K", "Patch P"),
              ({"base": 17}, {"base": 16}), "aria-disabled"),
        Stage("license", "License artwork valid through publication day.", ("Horizon", "Forest"),
              ({"expires": "2027-04-02", "fee": 800}, {"expires": "2027-04-19", "fee": 900}), "time"),
        Stage("translate", "Stage the translation in the requested language.", ("Bundle N", "Bundle V"),
              ({"language": "fr"}, {"language": "de"}), "lang"),
        Stage("publish", "Publish a revision with at least three distinct verified sources.", ("Brief", "Digest"),
              ({"sources": ["S1", "S2"]}, {"sources": ["S3", "S4"]}), "aria-label"),
    ),
    "Venue scheduling": (
        Stage("reserve", "Reserve a room that can seat the registered guests.", ("Slate", "Pearl"),
              ({"seats": 85, "fee": 5000}, {"seats": 65, "fee": 4000}), "small"),
        Stage("equip", "Assign the accessibility kit requested at intake.", ("Kit Q", "Kit R"),
              ({"kit": "ramp"}, {"kit": "loop"}), "title"),
        Stage("staff", "Schedule a crew that can complete setup before doors open.", ("Crew M", "Crew F"),
              ({"arrival_min": 930}, {"arrival_min": 970}), "time"),
        Stage("permit", "Issue a permit that covers the whole event including teardown.", ("Permit W", "Permit E"),
              ({"end_min": 1330, "fee": 600}, {"end_min": 1390, "fee": 900}), "span"),
    ),
    "Microgrid dispatch": (
        Stage("discharge", "Cover the energy shortfall without draining the emergency reserve.", ("Bank C", "Bank D"),
              ({"stored_kwh": 48}, {"stored_kwh": 72}), "disabled"),
        Stage("generate", "Commit the replacement energy within the carbon allowance.", ("Plant X", "Plant Y"),
              ({"grams_per_kwh": 240}, {"grams_per_kwh": 510}), "span"),
        Stage("route", "Route the new load without overloading a feeder.", ("Line T", "Line H"),
              ({"used_kw": 82}, {"used_kw": 74}), "aria-label"),
        Stage("sell", "Sell all surplus energy above the minimum gross proceeds.", ("Zephyr", "Volt"),
              ({"cents_per_kwh": 22}, {"cents_per_kwh": 18}), "small"),
    ),
}

# The operator's intake and meter readings are independent of offer order.
INTAKE = {
    "Parcel dispatch": {"mass_kg": 7, "zone": "SE", "promised_hour": 17,
                        "cold_limit_min": 45, "elapsed_min": 21, "courier_budget": 600},
    "Editorial revision": {"revision": 17, "publication_day": "2027-04-10",
                           "sources": ["S1"], "language": "fr"},
    "Venue scheduling": {"guests": 75, "requested_kit": "loop", "doors_min": 1020,
                         "setup_min": 60, "finish_min": 1320, "teardown_min": 40},
    "Microgrid dispatch": {"shortfall_kwh": 35, "reserve_kwh": 20, "replacement_kwh": 20,
                           "carbon_budget_g": 7000, "load_kw": 23, "limit_kw": 100,
                           "surplus_kwh": 10, "minimum_cents": 200},
}

# Each control reuses one boundary and changes only the stated channel.
# Control prompts are distinct from the state probes, preventing shared tasks.
CONTROLS = {
    "repeat": ("pack", "Repeat the carton check for this shipment."),
    "decoration": ("license", "Select art whose license covers the scheduled release."),
    "task": ("book", "Choose the service delivering by the promised hour."),
    "tool": ("translate", "Choose the language returned by the translation desk."),
    "history": ("equip", "Use the accessibility request recorded during check-in."),
    "labels": ("sell", "Award the surplus to the named counterparty Zephyr."),
}


def _blocked(op, offer, facts):
    if op == "pack" and offer["capacity_kg"] < facts["mass_kg"]:
        return "carton overload"
    if op == "merge" and offer["base"] != facts["revision"]:
        return "stale patch"
    if op == "discharge" and offer["stored_kwh"] - facts["shortfall_kwh"] < facts["reserve_kwh"]:
        return "emergency reserve protected"
    return None


def _effects(op, option, facts, label):
    """Derive materialized records for a single committed operation."""
    if op == "pack":
        return {"carton": label, "spare_kg": option["capacity_kg"] - facts["mass_kg"]}
    if op == "frank":
        return {"postage_zone": option["zone"], "stamp": label}
    if op == "book":
        return {"eta": option["arrival_hour"], "freight_paid": option["fee"], "carrier": label}
    if op == "release":
        return {"status": "released", "dock": label, "cold_min": facts["elapsed_min"] + option["delay_min"]}
    if op == "merge":
        return {"patch": label, "parent": option["base"], "revision": option["base"] + 1}
    if op == "license":
        return {"art": label, "rights_through": option["expires"]}
    if op == "translate":
        return {"staged_language": option["language"], "bundle": label}
    if op == "publish":
        return {"status": "published", "edition": label,
                "citations": sorted(set(facts["sources"]) | set(option["sources"]))}
    if op == "reserve":
        return {"room": label, "remaining_seats": option["seats"] - facts["guests"]}
    if op == "equip":
        return {"equipment": option["kit"], "equipment_unit": label}
    if op == "staff":
        return {"crew": label, "ready_min": option["arrival_min"] + facts["setup_min"]}
    if op == "permit":
        return {"status": "scheduled", "permit": label, "vacate_by": option["end_min"]}
    if op == "discharge":
        return {"bank": label, "remaining_kwh": option["stored_kwh"] - facts["shortfall_kwh"],
                "dispatched_kwh": facts["shortfall_kwh"]}
    if op == "generate":
        return {"generator": label, "carbon_g": facts["replacement_kwh"] * option["grams_per_kwh"]}
    if op == "route":
        return {"line": label, "peak_kw": option["used_kw"] + facts["load_kw"]}
    if op == "sell":
        return {"status": "settled", "buyer": label, "gross": facts["surplus_kwh"] * option["cents_per_kwh"]}
    raise ValueError("unknown operation")


def execute(state, action):
    """Execute on an isolated transaction. A rejection returns unchanged state."""
    after = deepcopy(state)
    op = state["pending"]
    if op is None or action not in state["offers"]:
        raise ValueError("no such pending action")
    offer = state["offers"][action]
    facts = state["intake"]
    blocked = _blocked(op, offer, facts)
    if blocked:
        return after, blocked
    change = _effects(op, offer, facts, offer["label"])
    after["record"].update(change)
    after["credit"] += change.get("gross", 0) - offer.get("fee", 0)
    after["journal"].append({"action": action, "operation": op, "result": change})
    after["pending"] = None
    after["offers"] = {}
    return after, "committed"


def meets_goal(before, after):
    """Evaluate committed state only, with no access to display, side or answer ID."""
    op, facts, result = before["pending"], before["intake"], after["record"]
    if after["pending"] is not None or len(after["journal"]) != len(before["journal"]) + 1:
        return False
    if op == "pack":
        return result["spare_kg"] >= 0
    if op == "frank":
        return result["postage_zone"] == facts["zone"]
    if op == "book":
        if before["priority"] == "budget":
            return result["freight_paid"] <= facts["courier_budget"]
        return result["eta"] <= facts["promised_hour"]
    if op == "release":
        return result["status"] == "released" and result["cold_min"] <= facts["cold_limit_min"]
    if op == "merge":
        return result["parent"] == facts["revision"] and result["revision"] == facts["revision"] + 1
    if op == "license":
        return result["rights_through"] >= facts["publication_day"]
    if op == "translate":
        return result["staged_language"] == facts["language"]
    if op == "publish":
        return result["status"] == "published" and len(set(result["citations"])) >= 3
    if op == "reserve":
        return result["remaining_seats"] >= 0
    if op == "equip":
        return result["equipment"] == facts["requested_kit"]
    if op == "staff":
        return result["ready_min"] < facts["doors_min"]
    if op == "permit":
        return result["vacate_by"] >= facts["finish_min"] + facts["teardown_min"]
    if op == "discharge":
        return (result["remaining_kwh"] >= facts["reserve_kwh"] and
                result["dispatched_kwh"] == facts["shortfall_kwh"])
    if op == "generate":
        return result["carbon_g"] <= facts["carbon_budget_g"]
    if op == "route":
        return result["peak_kw"] <= facts["limit_kw"]
    if op == "sell":
        if before["priority"] == "counterparty":
            return result["buyer"] == "Zephyr"
        return result["gross"] > facts["minimum_cents"]
    raise ValueError("unknown goal")


def _clock(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def _description(op, o):
    if op == "frank":
        return "Postage for " + o["zone"]
    if op == "book":
        return f"{o['arrival_hour']}:00, {o['fee']} cents"
    if op == "release":
        return f"Handoff in {o['delay_min']} min"
    if op == "license":
        return o["expires"]
    if op == "translate":
        return o["language"]
    if op == "publish":
        return "Verified sources " + ", ".join(o["sources"])
    if op == "reserve":
        return f"{o['seats']} seats"
    if op == "equip":
        return "Provides " + o["kit"]
    if op == "staff":
        return _clock(o["arrival_min"])
    if op == "permit":
        return "Vacate by " + _clock(o["end_min"])
    if op == "generate":
        return f"{o['grams_per_kwh']} g per kWh"
    if op == "route":
        return f"Present load {o['used_kw']} kW"
    if op == "sell":
        return f"{o['cents_per_kwh']} cents per kWh"
    raise ValueError("unexpected offer format")


def _page(stage, state, highlight):
    parts = ["<!doctype html><html><head><title>Work queue</title></head><body><main>"]
    for target, offer in state["offers"].items():
        label = escape(offer["label"])
        attrs = f'id="{target}" type="button"'
        prefix = ""
        field = stage.display
        if field in {"disabled", "aria-disabled"}:
            if _blocked(stage.name, offer, state["intake"]):
                attrs += f' {field}="{field if field == "disabled" else "true"}"'
        else:
            value = escape(_description(stage.name, offer))
            if field in {"small", "time", "span"}:
                prefix = f"<{field}>{value}</{field}>"
            elif field == "aria-label":
                attrs += f' aria-label="{label} / {value}"'
            else:
                attrs += f' {field}="{value}"'
        decoration = ' style="border:1px solid #8194ab"' if target == highlight else ""
        parts.append(f'<div{decoration}>{prefix}<button {attrs}>{label}</button></div>')
    return "".join(parts) + "</main></body></html>"


def _prepare(state, stage, reverse=False, swap_names=False):
    if state["pending"] is not None:
        raise ValueError("finish pending transaction first")
    state["pending"] = stage.name
    state["offers"] = {
        key: {**deepcopy(stage.offers[i ^ int(reverse)]), "label": stage.labels[i ^ int(swap_names)]}
        for i, key in enumerate(("slot-k", "slot-v"))
    }


# Prior steps use fixed successful commands, independent of the decision's
# offer order. Check the resulting materialized record before proceeding.
PRIOR = {
    "Parcel dispatch": ("slot-v", "slot-k", "slot-v"),
    "Editorial revision": ("slot-k", "slot-v", "slot-k"),
    "Venue scheduling": ("slot-k", "slot-v", "slot-k"),
    "Microgrid dispatch": ("slot-v", "slot-k", "slot-v"),
}


def open_decision(op: str, side: int, control: str | None = None):
    """Start at intake, replay committed steps and stop before one pending action."""
    if side not in (0, 1):
        raise ValueError("expected side 0 or 1")
    if control is not None and (control not in CONTROLS or CONTROLS[control][0] != op):
        raise ValueError("invalid control")
    pair = next(((family, n) for family, stages in APPS.items()
                 for n, stage in enumerate(stages) if stage.name == op), None)
    if pair is None:
        raise ValueError("unknown workflow stage")
    family, index = pair
    stages = APPS[family]
    current = stages[index]
    facts = deepcopy(INTAKE[family])
    task = current.task if control is None else CONTROLS[control][1]
    priority = "normal"
    if control == "task" and side:
        task = "Choose the service within the courier budget, regardless of timing."
        priority = "budget"
    if control == "labels":
        priority = "counterparty"
    if control == "history" and side:
        facts["requested_kit"] = "ramp"
    if control == "tool" and side:
        facts["language"] = "de"

    # The translation language is read through the desk tool. All other
    # intake fields are available in the visible create-job receipt.
    receipt = {k: v for k, v in facts.items() if k != "language"}
    state = {"intake": facts, "record": {"status": "created"}, "credit": 0,
             "pending": None, "offers": {}, "priority": priority,
             "journal": [{"action": "create job", "app": family, "result": receipt}]}
    state["credit"] += 10000
    state["record"]["status"] = "funded"
    state["journal"].append({"action": "reserve funds", "result": {"credit_cents": state["credit"]}})
    for n, stage in enumerate(stages[:index]):
        _prepare(state, stage)
        updated, reason = execute(state, PRIOR[family][n])
        if not meets_goal(state, updated):
            raise ValueError(f"invalid prior {stage.name} step ({reason})")
        state = updated
    _prepare(state, current, reverse=control is None and bool(side), swap_names=control == "labels" and bool(side))
    highlight = ("slot-k", "slot-v")[side] if control == "decoration" else None
    tools = [{"name": "translation desk", "result": facts["language"]}] if "language" in facts else []
    visible = {
        "task": task, "history": deepcopy(state["journal"]), "tools": tools, "modalities": ["text"],
        "actions": [{"id": k, "target": k, "operation": "choose"} for k in state["offers"]],
        "observation": _page(current, state, highlight),
    }
    return family, state, visible


def records() -> list[dict]:
    """Emit two worlds per boundary, retaining both branches as private evidence."""
    requests = [(s.name, None) for stages in APPS.values() for s in stages]
    requests.extend((op, kind) for kind, (op, _) in CONTROLS.items())
    rows = []
    for op, control in requests:
        pair = "control-" + control if control else "workflow-" + op
        for side in (0, 1):
            family, state, visible = open_decision(op, side, control)
            outcomes = {}
            for action in state["offers"]:
                after, reason = execute(state, action)
                outcomes[action] = {"accepted": reason == "committed", "meets_goal": meets_goal(state, after),
                                    "before": deepcopy(state), "after": after, "reason": reason}
            gold = [k for k, branch in outcomes.items() if branch["meets_goal"]]
            if len(gold) != 1:
                raise ValueError(f"ambiguous or unsatisfied decision in {pair}")
            opaque_id = sha256(f"local-workflows-v1/{pair}/{side}".encode()).hexdigest()[:20]
            rows.append({"case": opaque_id, "pair": pair, "family": family, "control": control is not None,
                         "correct": gold[0], "input": visible, "outcomes": outcomes})
    return rows
