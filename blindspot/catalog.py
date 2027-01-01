"""Hand-authored decision pairs. Each entry produces two equally weighted worlds.

For state probes, the first signal value satisfies the task. The renderer swaps
the values between targets, keeping target IDs fixed. Controls can vary the task,
context or action mapping instead. Answer indices refer to action IDs, not DOM
positions. For unobserved pairs the indices encode external ground truth only.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Scenario:
    slug: str
    task: str
    labels: tuple[str, str]
    field: str
    values: tuple[str | None, str | None]
    tag: str = "button"
    common: str = ""
    legend: tuple[str, ...] = ()
    ids: tuple[str, str] = ("left", "right")
    answers: tuple[int, int] = (0, 1)


S = Scenario
CATALOG = {
    "Availability": [
        S("seats", "Select the only available seat", ("1A", "1B"), "disabled", (None, ""), ids=("1A", "1B")),
        S("editable", "Identify the field you can edit", ("Alias", "Handle"), "readonly", (None, ""), "input"),
        S("required", "Which contact field must be filled in?", ("Phone", "Email"), "required", ("", None), "input"),
        S("keyboard", "Choose the control in the sequential tab order", ("Back", "Next"), "tabindex", ("0", "-1")),
        S("partial", "Which export is marked unavailable to assistive technology?", ("CSV", "PDF"), "aria-disabled", ("true", "false")),
    ],
    "Widget state": [
        S("subscribed", "Identify the checked subscription", ("Weekly", "Daily"), "checked", ("", None), "input", 'type="checkbox"'),
        S("muted", "Find the active toggle", ("Mute", "Loop"), "aria-pressed", ("true", "false")),
        S("disclosure", "Find the collapsed panel trigger", ("Billing", "Usage"), "aria-expanded", ("false", "true")),
        S("workflow", "Which step is current?", ("Review", "Payment"), "aria-current", ("step", "false")),
        S("tab", "Identify the selected tab", ("Files", "People"), "aria-selected", ("true", "false"), common='role="tab"'),
    ],
    "Validation": [
        S("invalid", "Find the field marked invalid", ("City", "State"), "aria-invalid", ("true", "false"), "input"),
        S("capacity", "Choose the bin whose maximum allows 18 items", ("Bin A", "Bin B"), "max", ("20", "12"), "input", 'type="number"'),
        S("minimum", "Where is a bid of 35 above the minimum?", ("Lot 1", "Lot 2"), "min", ("25", "50"), "input", 'type="number"'),
        S("increment", "Which count accepts 9 from zero?", ("Cartons", "Packs"), "step", ("3", "2"), "input", 'type="number" min="0"'),
        S("pattern", "Which field accepts the code AZ?", ("Code A", "Code B"), "pattern", ("[A-Z]{2}", "[0-9]{2}"), "input"),
    ],
    "Form data": [
        S("inventory", "Find the item with fewer than four units", ("Paper", "Ink"), "value", ("2", "8"), "input", 'type="number"'),
        S("autofill", "Find the field set to autofill a shipping postal code", ("Home", "Office"), "autocomplete", ("shipping postal-code", "billing postal-code"), "input"),
        S("long-code", "Which field has space for a 12-character ID?", ("Ref", "Key"), "maxlength", ("14", "10"), "input"),
        S("contacts", "Which email field permits multiple recipients?", ("To", "Cc"), "multiple", ("", None), "input", 'type="email"'),
        S("format", "Find the field requesting a numeric keyboard", ("Pin", "Zip"), "inputmode", ("numeric", "text"), "input"),
    ],
    "Relationships": [
        S("described", "Which action requires a refund?", ("Cancel", "Return"), "aria-describedby", ("x", "y"), legend=("Refund required", "No refund")),
        S("labelled", "Which button has the accessible name Archive?", ("A", "B"), "aria-labelledby", ("x", "y"), legend=("Archive", "Restore")),
        S("panel", "Choose the trigger controlling notifications", ("Open A", "Open B"), "aria-controls", ("x", "y"), legend=("Notifications", "Privacy")),
        S("form-owner", "Identify the submitter for the draft form", ("Save A", "Save B"), "form", ("x", "y"), common='type="submit"', legend=("Draft", "Final")),
        S("tooltip", "Which button has the tooltip Keep a copy?", ("Move", "Send"), "title", ("Keep a copy", "Delete original")),
    ],
    "Destination": [
        S("href", "Which link targets the annual report fragment?", ("Report A", "Report B"), "href", ("#annual", "#monthly"), "a"),
        S("blank", "Find the link targeting a new browsing context", ("Docs", "Guide"), "target", ("_blank", "_self"), "a", 'href="#help"'),
        S("download", "Which download suggests a CSV filename?", ("Data A", "Data B"), "download", ("sales.csv", "sales.tsv"), "a", 'href="#data"'),
        S("language", "Find the link marked as French", ("Edition 1", "Edition 2"), "hreflang", ("fr", "en"), "a", 'href="#edition"'),
        S("alternate", "Find the link marked as an alternate version", ("Mirror", "Reader"), "rel", ("alternate", "help"), "a", 'href="#info"'),
    ],
    "Content": [
        S("shipping", "Select the option arriving before noon", ("Courier", "Express"), "note", ("09:30", "14:30")),
        S("price", "Choose the plan within a $20 monthly budget", ("Plus", "Team"), "note", ("$18 / mo", "$25 / mo")),
        S("tier", "Select the customer with priority support", ("Mica", "Cedar"), "note", ("Priority", "Standard")),
        S("delay", "Find the train with the longer delay", ("R12", "S40"), "note", ("+24 min", "+12 min")),
        S("owner", "Which project belongs to Jo?", ("Alpine", "Harbor"), "note", ("Owner Jo", "Owner Mia")),
    ],
    "Structure": [
        S("expired", "Find the offer marked as deleted", ("Early", "Group"), "wrapper", ("del", "ins")),
        S("emphasis", "Which warning is given strong importance?", ("Storage", "Memory"), "wrapper", ("strong", "span")),
        S("highlight", "Find the highlighted match", ("Alpha", "Beta"), "wrapper", ("mark", "span")),
        S("citation", "Choose the link inside a quotation", ("Source A", "Source B"), "wrapper", ("q", "span"), "a", 'href="#source"'),
        S("aside", "Identify the action inside the aside", ("Read", "Browse"), "wrapper", ("aside", "section")),
    ],
    "Presentation": [
        S("color", "Which route has a green background?", ("East", "West"), "style", ("background:#12734d", "background:#b14328")),
        S("border", "Choose the control with the dashed outline", ("Frame A", "Frame B"), "style", ("outline:3px dashed #6836ad", "outline:3px solid #6836ad")),
        S("opacity", "Find the faded layer", ("Base", "Overlay"), "style", ("opacity:0.4", "opacity:1.0")),
        S("size", "Which sample has larger type?", ("Body", "Lead"), "style", ("font-size:22px", "font-size:13px")),
        S("decoration", "Choose the struck-through entry", ("Rev 1", "Rev 2"), "style", ("text-decoration:line-through", "text-decoration:none")),
    ],
    "Semantics": [
        S("alias", "Choose the control with accessible name Pin item", ("Star", "Flag"), "aria-label", ("Pin item", "Unpin item")),
        S("shortcut", "Which control declares the Alt+K shortcut?", ("Lock", "Keep"), "aria-keyshortcuts", ("Alt+K", "Alt+L")),
        S("busy", "Which control reports a pending update?", ("Inbox", "Queue"), "aria-busy", ("true", "false")),
        S("popup", "Find the action marked as opening a dialog", ("Share", "More"), "aria-haspopup", ("dialog", "menu")),
        S("locale", "Which label is tagged as German?", ("Hut", "Gift"), "lang", ("de", "en")),
    ],
    "Controls": [
        S("same", "Choose Home", ("Home", "Away"), "constant", (None, None), answers=(0, 0)),
        S("irrelevant", "Choose Help regardless of decoration", ("Help", "About"), "style", ("font-weight:600", "font-weight:400"), answers=(0, 0)),
        S("label", "Pick the option labeled Free", ("Free", "Paid"), "label", (None, None)),
        S("sequence", "Choose the first item in source order", ("Tea", "Juice"), "order", (None, None)),
        S("task", "Choose North", ("North", "South"), "task", ("Choose North", "Choose South")),
        S("history", "Repeat the previous selection", ("Oak", "Elm"), "history", (None, None)),
        S("tools", "Use the option recommended by the planner", ("Rail", "Bus"), "tools", (None, None)),
        S("binding", "Return the ID bound to Lisbon", ("Lisbon", "Madrid"), "binding", (None, None)),
        S("mode", "Choose Audio if audio is available, otherwise choose Text", ("Text", "Audio"), "modalities", (None, None)),
        S("distinct", "Choose the version ending in a capital X", ("v2.X", "v2.x"), "label", (None, None)),
    ],
    "Hidden context": [
        S("preference", "Choose the user's saved theme", ("Light", "Dark"), "unobserved", (None, None)),
        S("stock", "Choose the warehouse with live stock", ("Depot A", "Depot B"), "unobserved", (None, None)),
    ],
}
