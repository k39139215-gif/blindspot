# What the bound measures

Let `x` be a complete visible input, `a` a correct action ID, and `w(x,a)` the total positive integer weight of rows with that input and answer. Blindspot computes

~~~text
best  = sum over x of max over a of w(x,a)
total = sum over (x,a) of w(x,a)
ceiling = best / total
~~~

A deterministic policy must select a single action per distinct input. Selecting a most frequent correct ID achieves each group's maximum independently. A randomized policy's expected score is a convex combination of the same counts and cannot do better. On a particular randomized run, lucky guesses can exceed this expectation. For frequencies 3 and 1, always taking the majority answer achieves 3/4. A repeated input with one consistent correct ID has zero unavoidable loss.

The result assumes exactly one accepted action ID per world and no additional information before the choice. Look for inconsistent annotations or a missing channel before blaming an observation adapter. Use a new decision boundary after an inspection or follow-up question. History, memory, tool calls, modalities, allowed actions, instructions, screenshots and visible identifiers must all be faithfully captured. If the only available output is raw prompt bytes, preserve its presentation as a string or lossless encoding.

## Corpus construction

This section covers the original development corpus. See [locked workflows](workflows.md), [other observers](observers.md) and [the external slice](external.md) for their separate contracts. The [locked policy](../blindspot/locks/policy.json) fixes the development input reader and field list. The replay verifies hashes of the generator, decision records, policy code and manifests before scoring. The primary comparison includes every one of the 16 probes. Six controls are scored separately. Zero exact task, case, family or document overlap was found. Related UI mechanisms remain possible.

The reducer removes matching structures from both owned pages. A deletion must keep the independent semantic tree, action bindings and exact conflicting inputs, preserve equal byte lengths, and introduce no one-sided case identifier. The tests rederive answers from the reduced markup, including goal checks on the workflow transactions. Minimality means a fixed point under the paired deletion rules in [shrink.py](../blindspot/shrink.py). It gives no guarantee of global minimum length or rendered pixel equivalence.

The [catalog](../blindspot/catalog.py) defines 62 tasks or control specifications by hand. The renderer creates two equal-weight worlds per specification using a shared page shell and two stable targets. For the 50 page-state pairs it swaps the cue between the targets while keeping the order, labels and action bindings fixed. The independent [fixture predicates](../tests/test_fixtures.py) check that exactly one element satisfies each page-state task in each world. They also check equal byte lengths within these pairs to avoid a trivial page-length shortcut.

**Counting convention.** There are 50 page-state tasks across 10 families, 10 negative controls and 2 hidden-context pairs. They exercise 38 different restored field keys. The five nearby-content tasks share `note`, the five structural tasks share `wrapper`, and the five presentation tasks share `style`. These are distinct prompts and cue rules, with shared extraction mechanisms. The 124 world rows, 116 unique HTML strings and extra representations are generated from those specifications. There are zero additional seeded or combinatorial variants. This is a targeted diagnostic corpus, with no claim of 62 independent failure mechanisms or representative production sampling.

| Family | Pairs | Labels | Python pruner | Labels + fields | Source | Pruner + fields |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Availability | 5 | 5/10 | 5/10 | 10/10 | 10/10 | 10/10 |
| Widget state | 5 | 5/10 | 5/10 | 10/10 | 10/10 | 10/10 |
| Validation | 5 | 5/10 | 5/10 | 10/10 | 10/10 | 10/10 |
| Form data | 5 | 5/10 | 5/10 | 10/10 | 10/10 | 10/10 |
| Relationships | 5 | 5/10 | 5/10 | 10/10 | 10/10 | 10/10 |
| Destination | 5 | 5/10 | 6/10 | 10/10 | 10/10 | 10/10 |
| Content | 5 | 5/10 | 10/10 | 10/10 | 10/10 | 10/10 |
| Structure | 5 | 5/10 | 5/10 | 10/10 | 10/10 | 10/10 |
| Presentation | 5 | 5/10 | 5/10 | 10/10 | 10/10 | 10/10 |
| Semantics | 5 | 5/10 | 5/10 | 10/10 | 10/10 | 10/10 |
| Controls | 10 | 20/20 | 20/20 | 20/20 | 20/20 | 20/20 |
| Hidden context | 2 | 2/4 | 2/4 | 2/4 | 2/4 | 2/4 |
| **Total** | **62** | **72/124** | **78/124** | **122/124** | **122/124** | **122/124** |

The scorer groups globally. Family and pair names never partition a score. The demo gate checks for unintentional cross-pair overlaps. The ten controls include repeated consistent labels, irrelevant styling, swapped labels, reordering, changed tasks, prior selections, planner outputs, swapped action bindings, modality availability, and a one-letter case difference. The hidden-context cases assign different external facts to identical pages. Their correct answers are deliberate synthetic ground truth.

## Representation boundaries

Each action is an answer token with operation `choose` and a target matching an element ID. A disabled element can remain in the answer vocabulary. No click is executed. The binding control explicitly swaps which target each answer references. Do not supply the case suffix, fixture path, row order or oracle to a policy. Those values correlate with the answer by construction.

1. **Labels and IDs** preserve source order, visible label text and element IDs. The fixture reader uses the matching `aria-label` for labeled input elements. It does not derive a general accessible name.
2. **Labels plus fields** start with the same records. For each conflicting pair the reader tries every candidate attribute, linked text, nearby note or wrapper that it extracts. It reruns both decisions with a single key added. For ID references the key includes both reference and associated text. Only keys that separate a conflicting pair enter the shared allowlist. The same projection is then applied across all pages, including controls. This is an in-sample diagnostic search, with no held-out performance claim. The solver does not read a scenario's declared field to choose a fix.
3. **HTML source** retains the entire static page string including CSS. This offline baseline has access to hidden attributes. A browser user might see identical pixels while markup differs.
4. **AeroBrowse pruner** is the unmodified dictionary returned for the exact same HTML. Title, Markdown, numeric action IDs, metadata and length telemetry are all present. We check the ordered `id_attr` mapping and uniqueness of numeric IDs before scoring. We retain the common visible answer contract. This is a static parser experiment, separate from an MCP session, rendered accessibility tree, end-to-end browser run or model benchmark.
5. **Pruner plus fields** nests the unchanged pruner result beside the Blindspot projection. It resolves 44 of the 46 conflicting pairs in the recorded run. This is an external augmentation experiment. It makes no changes to AeroBrowse.

A higher ceiling can come from a useless identifier. `--probe` demonstrates that risk using a counterfactual extra-key removal. Never silently delete an agent-visible ID to create an apparent conflict.

## Integration provenance

The captured run used a clean local editable checkout with the public [AeroBrowse](https://github.com/k39139215-gif/aerobrowse) origin. The local Git revision was `7cf2888cba0e82c3964475939b78fb93861052e8`. Python distribution metadata reported `0.1.0` while the imported package and checkout declared `0.2.0`. The exact imported `pruner.py` had SHA-256 `7026493d1bc43f6164ffa9ca9b45c7421336a82b67da4d4bffa2b0eede365a36`. The parser used Beautiful Soup 4.14.3 with Python 3.12.10. Treat the recorded result as specific to those bytes. No claim is made about another release or the current upstream default branch.

Inspect the [raw inputs](../evidence/run/aerobrowse.jsonl), [source inputs](../evidence/run/source.jsonl), [augmented inputs](../evidence/run/supplemented.jsonl), and [individual field trials](../evidence/run/report.json). The independent replay test re-scores the saved rows without importing AeroBrowse. A new live component capture requires `demo --aerobrowse`.
