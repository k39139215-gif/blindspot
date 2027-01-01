# Blindspot 0.1.0 · local verification

## Results

| Check | Observation |
| --- | --- |
| [Reference](reference.txt) | Original and [copied script](../reference/blindspot.py) matched byte for byte. Labels alone yielded 1/2. Restoring disabled yielded 2/2. |
| [Python 3.12.10](release.txt) | All 44 tests passed in a temporary source copy on Windows. |
| [Python 3.14.0](python314.txt) | All 44 tests passed on Windows. |
| Independent mathematical check | For 729 weighted samples the grouped score agreed with exhaustive search over 27 policies per sample. The comparison algorithm also matched direct case-pair enumeration for 50 seeded samples. |
| Independent fixture check | Separate markup predicates checked the 100 page-state decisions. The controls and external-fact pairs have separate invariants. |
| Fresh component capture | Running the installed Python pruner again on the same HTML reproduced all five exported JSONL files byte for byte. See [provenance](../docs/method.md). |
| [Paired comparison](comparison.json) | The augmented pruner representation resolved 44 contradictory case pairs. Two persisted and zero appeared. |
| Offline wheel install | pip built a wheel locally using setuptools 84.0.0. It installed into an empty virtual environment without dependencies or index access. The installed CLI produced the same five default artifacts as the clean source copy. |
| CI behavior | The lossy seat gate exited 1 and the restored seat gate exited 0. Reversing the fix triggered `--fail-on-new`. Missing AeroBrowse produced exit 2 without a substitute report. |
| Leakage | Unique visible trace IDs permitted 4/4. The diagnostic omission yielded 3/4 while preserving the original audit. |

## Reproduce

~~~sh
python -m unittest discover -s tests -v
python -m blindspot demo --check
python -m blindspot compare evidence/run/aerobrowse.jsonl evidence/run/supplemented.jsonl --fail-on-new --json
python tools/verify_release.py
~~~

The last command needs pip, venv and compatible setuptools already installed. It copies the checkout into a temporary directory, builds a wheel with index access disabled and tests the console command outside the checkout. Add `--aerobrowse` to verify the five frozen datasets against an actual installed component. Add `--wheels PATH` to retain the tested wheel. The [recorded log](release.txt) lists exit codes in brackets. Codes 1 and 2 are expected on the negative checks. The wheel digest identifies the local build. Rebuild timestamps can differ.

The SHA-256 of the original proof and preserved copy was `6c94a13645805f7b20c36c2b808340535955f61bbb3aad67f57fa0a5500d941a`.

## Report inspection

The Codex in-app browser loaded the static [report](run/index.html) over loopback. The two seat previews showed the disabled state on opposite buttons. The restoration control changed the ceiling from 1/2 to 2/2 and exposed complementary booleans. The pruner and augmented views, suite totals, warehouse search, unresolved source view and method panel were checked. Desktop and narrow-screen checks covered 1220 × 755 and 390 × 844 viewports. No page console warnings or errors were reported during these checks.

Direct `file://` navigation was blocked by the in-app browser's URL policy. The report embeds its data, scripts, styles and page previews. To use loopback from the project root, run `python -m http.server 8462 --bind 127.0.0.1 --directory evidence/run` and visit `http://127.0.0.1:8462/`. No server is required for scoring.

These checks are local. The [hosted CI workflow](../.github/workflows/ci.yml) has not been run here. No machine-learning model was invoked, and the pruner experiment did not launch a browser session.
