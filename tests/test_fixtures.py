"""Cross-check the catalogue without using the projection to infer its own gold."""
import re
import unittest
import xml.etree.ElementTree as ET
from collections import Counter

from blindspot.adapters import FixtureReader
from blindspot.fixtures import scenarios


# Hand-checked predicates on the rendered HTML. No reference to Scenario.values,
# Scenario.answers, case names, projection internals, or A/B position is needed.
ATTRIBUTES = {
    "seats": ("disabled", None), "editable": ("readonly", None), "required": ("required", ""),
    "keyboard": ("tabindex", "0"), "partial": ("aria-disabled", "true"),
    "subscribed": ("checked", ""), "muted": ("aria-pressed", "true"),
    "disclosure": ("aria-expanded", "false"), "workflow": ("aria-current", "step"),
    "tab": ("aria-selected", "true"), "invalid": ("aria-invalid", "true"),
    "autofill": ("autocomplete", "shipping postal-code"), "contacts": ("multiple", ""),
    "format": ("inputmode", "numeric"), "tooltip": ("title", "Keep a copy"),
    "href": ("href", "#annual"), "blank": ("target", "_blank"),
    "download": ("download", "sales.csv"), "language": ("hreflang", "fr"),
    "alternate": ("rel", "alternate"), "color": ("style", "background:#12734d"),
    "border": ("style", "outline:3px dashed #6836ad"), "opacity": ("style", "opacity:0.4"),
    "size": ("style", "font-size:22px"), "decoration": ("style", "text-decoration:line-through"),
    "alias": ("aria-label", "Pin item"), "shortcut": ("aria-keyshortcuts", "Alt+K"),
    "busy": ("aria-busy", "true"), "popup": ("aria-haspopup", "dialog"), "locale": ("lang", "de"),
}
RELATIONS = {
    "described": ("aria-describedby", "Refund required"), "labelled": ("aria-labelledby", "Archive"),
    "panel": ("aria-controls", "Notifications"), "form-owner": ("form", "Draft"),
}
NOTES = {"shipping": "09:30", "price": "$18 / mo", "tier": "Priority",
         "delay": "+24 min", "owner": "Owner Jo"}
PARENTS = {"expired": "del", "emphasis": "strong", "highlight": "mark",
           "citation": "q", "aside": "aside"}


def satisfies(slug, node, container, ids):
    if slug in ATTRIBUTES:
        key, expected = ATTRIBUTES[slug]
        return node.get(key) == expected
    if slug in RELATIONS:
        key, expected = RELATIONS[slug]
        return ids[node.attrib[key]].text == expected
    if slug in NOTES:
        return container.findtext("small") == NOTES[slug]
    if slug in PARENTS:
        return container.find(PARENTS[slug]) is not None
    if slug == "capacity":
        return int(node.attrib["max"]) >= 18
    if slug == "minimum":
        return int(node.attrib["min"]) < 35
    if slug == "increment":
        return (9 - int(node.attrib["min"])) % int(node.attrib["step"]) == 0
    if slug == "pattern":
        return re.fullmatch(node.attrib["pattern"], "AZ") is not None
    if slug == "inventory":
        return int(node.attrib["value"]) < 4
    if slug == "long-code":
        return int(node.attrib["maxlength"]) >= 12
    raise AssertionError(f"Missing independent predicate for {slug}")


def document(page):
    # Our script-free fixture dialect needs just two void tags closed for XML.
    markup = page.removeprefix("<!doctype html>")
    return ET.fromstring(re.sub(r"<(meta|input) ([^>]+)>", r"<\1 \2 />", markup))


class FixtureTest(unittest.TestCase):
    def test_counts_and_unique_cases(self):
        cases = list(scenarios())
        self.assertEqual(cases, list(scenarios()))
        self.assertEqual(len(cases), 62)
        self.assertEqual(len({s.slug for _, s, _ in cases}), 62)
        self.assertEqual(len({w.case for _, _, pair in cases for w in pair}), 124)
        counts = Counter(family for family, _, _ in cases)
        self.assertEqual(counts.pop("Controls"), 10)
        self.assertEqual(counts.pop("Hidden context"), 2)
        self.assertEqual(sorted(counts.values()), [5] * 10)

    def test_action_bijections_and_local_references(self):
        for _, spec, pair in scenarios():
            for w in pair:
                with self.subTest(case=w.case):
                    page = document(w.html)
                    ids = [e.get("id") for e in page.iter() if "id" in e.attrib]
                    self.assertEqual(len(ids), len(set(ids)))
                    targets = [e.get("id") for e in page.iter() if e.tag in {"input", "button", "a"}]
                    self.assertCountEqual(targets, spec.ids)
                    self.assertEqual([x["id"] for x in FixtureReader(w.html).labels], targets)
                    self.assertCountEqual([a["target"] for a in w.actions], targets)
                    self.assertCountEqual([a["id"] for a in w.actions], spec.ids)
                    self.assertTrue(all(a["operation"] == "choose" for a in w.actions))
                    self.assertIn(w.correct, spec.ids)
                    self.assertIsNone(page.find(".//script"))
                    for link in page.iter("a"):
                        self.assertTrue(link.get("href").startswith("#"))
                        self.assertIn(link.get("href")[1:], ids)
                    for control in page.iter("input"):
                        label = page.find(f".//label[@for='{control.get('id')}']")
                        self.assertEqual(label.text, control.get("aria-label"))

    def test_each_gold_action_selects_the_unique_matching_element(self):
        for family, spec, pair in scenarios():
            if family in {"Controls", "Hidden context"}:
                continue
            for w in pair:
                with self.subTest(case=w.case):
                    page = document(w.html)
                    ids = {e.get("id"): e for e in page.iter() if e.get("id")}
                    match = []
                    for unit in page.findall(".//div[@class='unit']"):
                        node = next(e for e in unit.iter() if e.tag in {"input", "button", "a"})
                        if satisfies(spec.slug, node, unit, ids):
                            match.append(node.get("id"))
                    answer = [a["target"] for a in w.actions if a["id"] == w.correct]
                    self.assertEqual(match, answer)

    def test_one_discriminating_field_and_no_incidental_cues(self):
        for family, spec, (a, b) in scenarios():
            if family in {"Controls", "Hidden context"}:
                continue
            with self.subTest(pair=spec.slug):
                self.assertNotEqual(a.correct, b.correct)
                self.assertEqual(len(a.html.encode()), len(b.html.encode()))
                for key in ("task", "actions", "history", "modalities", "tools"):
                    self.assertEqual(getattr(a, key), getattr(b, key))
                left, right = FixtureReader(a.html), FixtureReader(b.html)
                self.assertEqual(left.labels, right.labels)
                fields = left.available | right.available
                differences = {k for k in fields if left.project([k]) != right.project([k])}
                self.assertEqual(differences, {spec.field})

    def test_hidden_context_stays_hidden_even_in_source(self):
        for family, spec, (a, b) in scenarios():
            if family == "Hidden context":
                with self.subTest(pair=spec.slug):
                    self.assertNotEqual(a.correct, b.correct)
                    for key in ("html", "task", "actions", "history", "modalities", "tools"):
                        self.assertEqual(getattr(a, key), getattr(b, key))

    def test_negative_controls_have_only_the_intended_visible_differences(self):
        changes = {
            "same": set(), "irrelevant": {"html"}, "label": {"html"},
            "sequence": {"html", "actions"}, "task": {"task"}, "history": {"history"},
            "tools": {"tools"}, "mode": {"modalities"}, "binding": {"actions"}, "distinct": {"html"},
        }
        keys = ("html", "task", "actions", "history", "modalities", "tools")
        for family, spec, (a, b) in scenarios():
            if family != "Controls":
                continue
            with self.subTest(pair=spec.slug):
                changed = {key for key in keys if getattr(a, key) != getattr(b, key)}
                self.assertEqual(changed, changes[spec.slug])
                for w in (a, b):
                    labels = {e.get("id"): e.text for e in document(w.html).iter("button")}
                    mapping = {action["id"]: action["target"] for action in w.actions}
                    choice = labels[mapping[w.correct]]
                    if spec.slug == "history":
                        self.assertEqual(w.correct, w.history[0]["previous_choice"])
                    elif spec.slug == "tools":
                        self.assertEqual(choice, w.tools[0]["planner"])
                    elif spec.slug == "task":
                        self.assertEqual(f"Choose {choice}", w.task)
                    elif spec.slug == "sequence":
                        self.assertEqual(mapping[w.correct], next(iter(labels)))
                    elif spec.slug == "mode":
                        self.assertEqual(choice, "Audio" if "audio" in w.modalities else "Text")
                    else:
                        expected = {"same": "Home", "irrelevant": "Help", "label": "Free",
                                    "binding": "Lisbon", "distinct": "v2.X"}
                        self.assertEqual(choice, expected[spec.slug])
