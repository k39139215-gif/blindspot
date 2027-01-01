# Blindspot 0.2.0

**Can a browser agent tell which action is correct from the input it actually receives?**

Blindspot finds identical inputs that require different actions. It shows the two worlds, tests missing fields one at a time, and calculates how much of the labeled sample an ideal one-choice policy could get right. No model, API key, browser driver, or network access is needed for the default run.

~~~sh
python -m blindspot explore
~~~

Run from the project root with Python 3.10 or newer. Open **blindspot-explorer.html** with JavaScript enabled, or open the [ready-made explorer](evidence/v2/explorer.html) from the extracted ZIP. The HTML is self-contained. For a browser that blocks local files, run `python -m http.server 8472 --bind 127.0.0.1 --directory evidence/v2` and open `http://127.0.0.1:8472/explorer.html`.

### A one-minute tour

1. In **Seats**, compare the two pages and the two correct IDs. Select **Reveal disabled state** to see what changes for the agent.
2. In **Color**, reveal the recorded MiniWoB++ box colors. Then try **Control**. Adding positions changes the observations but leaves the same answer correct in both worlds.
3. Choose **Inspect in explorer** to check the complete inputs, switch among five datasets, filter unresolved cases or export a pair. **Import JSONL** accepts your own before and after traces. Imported markup is displayed as text. Reduced HTML repros are available for supported built-in fixtures only.

[Desktop preview](evidence/v2/desktop.jpg) · [Narrow preview](evidence/v2/mobile.jpg) · [External example](evidence/v2/external.jpg) · [Original demo with Python pruner](evidence/run/index.html)

## Start with the seats

The instruction is **Select the only available seat**. The agent must return either `1A` or `1B`. Both answers are in its action vocabulary on both pages.

| World | Page state | What reaches the labels-only agent | Correct ID |
| --- | --- | --- | --- |
| A | 1B is disabled | `1A, 1B` | `1A` |
| B | 1A is disabled | `1A, 1B` | `1B` |

The task, history, action bindings, available modalities and tool results are identical. An agent forced to give the same answer in both worlds can get **1/2**. Select **Frozen fields** to restore the disabled state. Each world now has a distinct representation and the ceiling rises to **2/2**. The correct IDs stay fixed.

~~~sh
python -m blindspot audit examples/seats.jsonl
python -m blindspot compare examples/seats.jsonl examples/seats-restored.jsonl --fail-on-new
python -m blindspot audit examples/seats-restored.jsonl --max-conflicts 0
~~~

## What survived a new set of tasks?

The 38 fields selected on development data distinguished **11 of 16** previously conflicting workflow probes. Five conflicts remain. The separately captured Python pruner had eight conflicts on the probes. Appending that same frozen projection resolved all eight. All six controls stayed conflict-free in every view. These are single-decision sample ceilings. No language model was evaluated.

| Locked input | 32 probe decisions, conflicts | 12 control decisions, conflicts | All 44, conflicts |
| --- | ---: | ---: | ---: |
| Labels | 16/32, 16 | 12/12, 0 | 28/44, 16 |
| Frozen fields | 27/32, 5 | 12/12, 0 | 39/44, 5 |
| AeroBrowse Python pruner | 24/32, 8 | 12/12, 0 | 36/44, 8 |
| Pruner with frozen fields | 32/32, 0 | 12/12, 0 | 44/44, 0 |
| HTML source | 32/32, 0 | 12/12, 0 | 44/44, 0 |

The [policy](blindspot/locks/policy.json) was frozen before [workflow membership](blindspot/locks/holdout.json) and scoring. Four internally authored apps have stateful transactions and separate goal checks. The authors knew the fixture conventions and planned domains. The tasks share some familiar markup with development. This is a local prospective check without external preregistration or full blinding. The cohort is now exposed. Changes to the policy or new confirmatory trials need a fresh split and protocol. The other observers and local model plan use development only.

~~~sh
python -m blindspot evaluate --check
python -m blindspot shrink --split holdout --mode restored
python tools/independent_check.py
~~~

The default replay uses three standard-library representations. Add `--aerobrowse` only with the pinned Python component. See the [workflow design](docs/workflows.md), [complete locked results](evidence/v2/holdout/report.json), [independent replay](evidence/v2/independent.json) and [reduced unresolved example](evidence/v2/reduced-workflow/reductions.json).

## Development results

The corpus contains **62 authored pairs** and 124 equally weighted decisions. Fifty pairs change a page signal, ten are negative controls, and two require an external fact. The renderer produces 116 distinct HTML documents. Several controls deliberately reuse a page. No generated variants are counted as extra scenarios.

| Input representation | Distinct inputs | Conflicting groups | One-choice ceiling |
| --- | ---: | ---: | ---: |
| Labels and stable IDs | 70 | 52 | 72/124 (58.1%) |
| Installed AeroBrowse `SemanticPruner`, full output | 76 | 46 | 78/124 (62.9%) |
| AeroBrowse Rust pruner, isolated harness | 76 | 46 | 78/124 (62.9%) |
| Browser Use Markdown conversion, isolated functions | 79 | 43 | 81/124 (65.3%) |
| Playwright ARIA serializer in the in-app browser | 90 | 32 | 92/124 (74.2%) |
| Labels plus tested page fields | 121 | 2 | 122/124 (98.4%) |
| Pruner output plus Blindspot's separate projection | 121 | 2 | 122/124 (98.4%) |
| HTML source | 121 | 2 | 122/124 (98.4%) |

These are **analytical ceilings on this designed sample**. They measure separability at one decision boundary. They do not measure model accuracy, the frequency of real-world failures or the capability of an entire browser agent. The cases intentionally target information loss. A lookup table can exploit incidental differences. An agent that can inspect another field, ask a question or call a tool has a different information boundary.

The installed Python pruner distinguishes the destination fragment and five nearby-content pairs that labels alone merge. The two remaining conflicts after restoration concern a saved preference and live inventory. Both worlds in each pair have byte-identical HTML. No page-only serializer can recover those external facts.

See the [family breakdown and integration provenance](docs/method.md), [machine-readable results](evidence/run/report.json) and [verification record](evidence/verification.md).

## Three external tasks

Two local passes through the pinned MiniWoB++ HTML tasks produced matching terminal rewards. The [independent replay](evidence/v2/external-check.json) checks all **658 candidate actions per pass**, including rejected episodes. The 288 seed variants represent three tasks. We retained 231 decisions with two or more candidates and a unique winner.

| Upstream task and field added | Included / attempted | Conflicting input groups | One-choice ceiling |
| --- | ---: | ---: | ---: |
| [click-color](docs/external.md) · background color | 32/32 | 7 → 0 | 22/32 → 32/32 |
| [click-button](docs/extension.md) · button text | 71/128 | 13 → 0 | 54/71 → 71/71 |
| [click-test-2](docs/extension.md) · position control | 128/128 | 0 → 0 | 128/128 → 128/128 |

For click-button, 41 seeds had only one candidate and 16 had multiple winners. The [exclusion list](evidence/v2/extension/run/report.json) preserves every seed and reason. None of the three comparisons created a new conflict. The two additional tasks used a [separate protocol](evidence/v2/extension/protocol.json) fixed before capture. These exploratory representations are specific to each task. They do not test transfer of the 38 fields, full benchmark success or physical click accuracy.

## Model trials and component replay

The [paired CPU runner](docs/models.md) reports **NOT_RUN**. No eligible local GGUF weights or installed llama-cpp-python backend were found in the [checked locations](evidence/v2/models/inventory-current.json). The [plan](evidence/v2/models/paired-plan.json) contains three unique prompts per seed for five paired seeds. The [scorer](evidence/v2/models/replay.json) verified zero observed calls and null measurements. Whether restoring information improves a model's decisions remains unknown.

~~~sh
python -m blindspot external
python -m blindspot extension --check
python tools/check_external.py
python -m blindspot trials
python -m blindspot verify-trials evidence/v2/models/paired-plan.json
python -m blindspot capture playwright-component --replay evidence/v2/integrations
python tools/check_recordings.py
~~~

The source ZIP contains the full evidence and tools. The dependency-free wheel includes both HTML templates, all three locked manifests, the fixture generators and the external data for the guided demo. Commands that read full recordings require paths into the extracted ZIP. [Observer documentation](docs/observers.md) distinguishes the component recaptures from offline replay. The Playwright JavaScript serializer ran in the in-app browser. The separate Python locator path remains **NOT_RUN**.

## Audit your own representation

Record one JSONL row per decision. Put every agent-visible channel inside `input` and keep evaluator IDs and correct labels outside. Read the [input contract](docs/input.md) before interpreting a conflict. It covers exact matching, weights, action aliases, screenshots, label quality and leakage.

~~~sh
python -m blindspot audit examples/seats.jsonl --html witnesses.html
python -m blindspot explore --before examples/seats.jsonl --after examples/seats-restored.jsonl --out seats.html
python -m blindspot shrink --pair seats
python -m blindspot audit examples/seats.jsonl --json
python -m blindspot audit examples/trace-ids.jsonl --probe trace_id
python -m blindspot compare evidence/run/aerobrowse.jsonl evidence/run/supplemented.jsonl --fail-on-new
~~~

- `audit` reports the largest conflicts first. Use `--max-conflicts 0` to fail CI on any conflict. A probe tests the effect of omitting an extra visible key and leaves the main score unchanged.
- `compare` matches cases across files and allows only the observation to change within the decision contract. It catches new conflicting pairs even when another fix hides the regression in the aggregate score.
- `demo --out PATH --check` regenerates the fixtures, JSONL inputs, JSON summary, per-field trials and offline explorer. Choose a dedicated directory. Reruns replace the named files there.
- `explore` reads up to 500 rows and 4 MiB per trace. A generated HTML file contains the full embedded input. Review the data before sharing that file. The CLI can audit larger traces without the explorer.

A successful command exits 0. A failed gate exits 1. Invalid data, incompatible comparisons and command errors exit 2.

## Reproduce the optional integration

~~~sh
python -B -m blindspot demo --aerobrowse --check --out pruner-report
~~~

This explicitly requires a compatible local Python installation that exports `aerobrowse.SemanticPruner`. It calls `prune(html)` on owned strings without launching a browser, contacting sites or interacting with accounts. It retains the full returned dictionary and checks the action mapping. Missing or incompatible components fail the run. The default run includes only the three offline baselines. The [saved pruner inputs](evidence/run/aerobrowse.jsonl) can be re-scored without installing AeroBrowse.

## Develop

~~~sh
python -m unittest discover -s tests -v
python -m blindspot demo --check
~~~

For a clean build and command-line smoke test, run `python tools/verify_release.py` with pip, venv and a compatible setuptools already installed. All package operations in that check are offline. Add `--aerobrowse` to compare an installed component against the recorded payloads. The [verification record](evidence/verification.md) includes commands to reproduce the package checks and separates the intact v0.1.0 archive from later edits to its working copy.

Running from source needs only the standard library. For the `blindspot` console command, install a built wheel with `python -m pip install --no-index --no-deps path/to/file.whl`, substituting the actual file. Building from source uses setuptools as declared in [pyproject.toml](pyproject.toml).

- [Scorer and strict JSONL reader](blindspot/core.py) · [matched comparisons](blindspot/compare.py)
- [Scenario catalog](blindspot/catalog.py) · [HTML renderer](blindspot/fixtures.py) · [observation adapters](blindspot/adapters.py)
- [Field trials and regression checks](blindspot/suite.py) · [offline report template](blindspot/report.html)
- [Original two-seat proof](reference/blindspot.py) · [test suite](tests) · [CI](.github/workflows/ci.yml)

To add a pair, start with independent JSONL files and the comparison command. Keep the published development and holdout manifests unchanged. For a new experiment, freeze a separate version of the protocol before scoring and keep independent decision predicates with the new fixtures.

[MIT license](LICENSE)
