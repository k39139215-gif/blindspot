# Blindspot 0.2.0 · local verification

**Local package checks passed on Windows.** Both Python installations ran 99 tests. The release wheel installed in a fresh virtual environment outside the checkout, with index access disabled. The regression gates, independent replays and self-contained explorer agreed with the recorded data. The [CI workflow](../.github/workflows/ci.yml) is included. Hosted CI has not run here.

The reported ceilings measure the best possible single choice for the observed sample. Model inference and the Playwright Python locator capture remain **NOT_RUN**. No production success rate or general browser-agent ranking follows from this release.

## Release checks

| Check | Observed result |
| --- | --- |
| [Python 3.12.10 release log](v2/release.txt) | 99 tests passed in a temporary source copy. The original two-seat example matched its saved output. The live Python pruner reproduced all five development JSONLs and all six workflow JSONLs byte for byte. |
| [Python 3.14.0 suite](v2/tests-314.txt) | The same 99 tests passed. This second run covers the source suite. The clean build used Python 3.12.10. |
| [Build and install](../tools/verify_release.py) | The verifier compared 29 package files, the README, license and console entry point with source and checked all 34 wheel RECORD hashes. The installed CLI reproduced the source demo and explorer. The seat gate and reverse comparison correctly exited 1. Missing optional components exited 2. |
| [Independent scorer](v2/independent.json) | The seals, exact-input grouping, matched changes, action envelopes and disjointness checks passed. No task, case ID, family name or document bytes matched across splits. Shared markup conventions remain possible. |
| [Development](run/report.json) | 62 authored pairs. The original Python pruner had 46 conflicts. The separate projection resolved 44, left two requiring outside knowledge and created zero. This historical report preserves the original 0.1.0 version tag. |
| [Locked workflows](v2/holdout/report.json) | For 16 probe pairs, the frozen fields resolved 11, left five and created zero. Augmenting the Python pruner resolved all eight of its conflicts. The six controls stayed conflict-free in every view. |
| [Observer recaptures](v2/integrations/recapture.json) | The Rust pruner, both Browser Use converter configurations and Playwright JavaScript serializer reproduced the original 124 rows each. [Independent totals](v2/recordings.json) and [observer contracts](../docs/observers.md) separate component runs from replay. The Python locator path had zero captures. |
| [External outcomes](v2/external-check.json) | Three upstream tasks and 658 alternative actions per pass. The [color log](v2/external/branches.txt) covers 128 outcomes. The [two-task recording](v2/extension/recording.json) covers 530 per pass. Both runs agreed for each task. |
| [Local model plan](v2/models/paired-plan.json) | Five paired seeds on development seats, 15 planned calls for 20 decision scores. [Offline replay](v2/models/replay.json) confirms zero observed calls and null measurements. The [inventory](v2/models/inventory-current.json) found no compatible installed backend or approved weights in scope. |

### External exclusions and control

The [click-color analysis](../docs/external.md) kept all 32 seeds. The ceiling rose from 22/32 to 32/32 after including color. The [additional tasks](../docs/extension.md) used a separate pinned protocol. Button text changed 54/71 to 71/71. Among 128 attempted button seeds, 41 offered one candidate and 16 had multiple correct actions. Their rewards and [exclusions](v2/extension/run/report.json) remain available. Adding coordinates in the control split one input into 118 distinct inputs while the ceiling stayed 128/128. All three comparisons had zero new conflicting pairs. These are exploratory results on task-specific encodings of programmatic DOM actions.

## Original archive and working copy

The [archive reconciliation](v2/baseline-integrity.json) checks the unchanged pre-existing inventory. The 0.1.0 ZIP, wheel and original checksum file matched their expected SHA-256 values. All 44 source members matched by path and hash, were extracted to a fresh reference directory and matched again. The five archived development JSONLs also match this project. The [historical checks](verification-0.1.md) describe that original release.

The separate 0.1.0 working copy has **35 unchanged files, nine changed files, zero missing files and 35 extras**. None of the nine changes disappears after normalizing line endings. The changed files are `MANIFEST.in`, `README.md`, five files under `blindspot/` (`adapters.py`, `cli.py`, `render.py`, `report.html` and `suite.py`), `docs/method.md` and `tools/verify_release.py`. The separate extra-file map lists 19 bytecode caches, 11 engine evidence files and five other source, documentation or utility files.

The strict working-copy check still fails at `MANIFEST.in` as expected. It has not been relaxed. The ordinary independent replay records `original_release: NOT_REQUESTED` because it reads this release alone. The local reconciliation separately records archive **PASS** and working tree **DRIFT**. No original file was replaced or rebaselined.

These workspace-only commands require the original inventory and artifacts. Choose a new reference path for each extraction. The last command is the deliberate drift check.

~~~sh
python -B tools/reconcile_baseline.py --manifest ../../work/v2/baseline.json --outputs .. --extract ../../work/v2/another-reference
python -B tools/independent_check.py --baseline ../../work/v2/baseline.json
~~~

## Explorer checks

The [saved explorer](v2/explorer.html) ran over loopback in the Codex in-app browser. [The UI record](v2/ui-checks.json) identifies the tested HTML and each preview by SHA-256. The generated file includes data, CSS and JavaScript. Direct file navigation was unavailable in that browser. Desktop and narrow-frame checks covered widths of 1280, 390 and 320 pixels. The narrow view simulates layout without a physical mobile device.

- The guided **Seats** and **Color** pairs each changed from 1/2 to 2/2. The coordinate **Control** stayed 2/2. The guided diagrams show page state and the comparison exposes the exact text-only input.
- All five datasets reproduced Python totals on 124, 44, 32, 71 and 128 rows. The explorer displayed six workflow controls and five unresolved probes. Complete inputs and individual fields were inspected.
- Loading both seat files in reverse order yielded one new conflict and a 2/2 to 1/2 change. The exported pair and reduced repro matched Python, including actions and answers.
- Duplicate keys failed on line 1. Numeric tokens `1` and `1.0` stayed distinct. Imported markup appeared as text and created no image or preview frame.
- All preview images are under 100,000 bytes. The [desktop](v2/desktop.jpg), [mobile](v2/mobile.jpg) and [external](v2/external.jpg) JPEGs contain 74,254, 57,878 and 77,553 bytes respectively.

~~~sh
python -m http.server 8472 --bind 127.0.0.1 --directory evidence/v2
~~~

Open `http://127.0.0.1:8472/explorer.html` locally. Files generated with private input embed those traces. Review them before sharing.

## Reductions

[Independent outcome predicates](../tests/test_prospective.py) checked all 71 reduction records. This counts 66 distinct cases, with five workflows reduced under two observation modes. The 50 development cases shrank from 150,854 to 15,418 HTML bytes. The 16 workflow cases shrank from 8,302 to 4,462 bytes. The five residual frozen-field cases shrank from 2,634 to 1,434 bytes. See the reduced [seats](v2/reduced/reductions.json) and [cold-chain handoff](v2/reduced-workflow/reductions.json). Each result is a fixed point under the declared paired deletions. Imported traces have no inferred ground-truth oracle.

## Reproduce from an extracted source ZIP

Run from the project root. The default checks use the standard library. The last block also requires pip, venv and compatible setuptools installed locally.

~~~sh
python -B -m unittest discover -s tests -v
python -B -m blindspot demo --check
python -B -m blindspot evaluate --check
python -B -m blindspot explore
python -B -m blindspot external
python -B -m blindspot extension --check
python -B -m blindspot verify-trials evidence/v2/models/paired-plan.json
python -B tools/independent_check.py
python -B tools/check_recordings.py
python -B tools/check_external.py
~~~

For the distributed ZIP, wheel and checksum file together in the parent directory, run `python -B tools/distribution.py verify ..`. To make a new local build, use a fresh external destination.

~~~sh
python -B tools/verify_release.py --wheels ../blindspot-build
python -B tools/distribution.py build ../blindspot-build
python -B tools/distribution.py verify ../blindspot-build
~~~

The [distribution tool](../tools/distribution.py) checks the source member list and bytes, wheel contents, internal hashes and versioned SHA-256 manifest. The build uses a fixed timestamp by default. Toolchain and operating-system differences can change rebuilt archive bytes. The recorded release check used `python -B tools/verify_release.py --aerobrowse --wheels ../blindspot-build` with a fresh wheel directory and the [pinned Python component](../docs/method.md) installed. Omit that flag when replaying from the archive alone. The packaged recordings preserve the optional observations.
