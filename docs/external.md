# MiniWoB++ click-color

The [separate button and position study](extension.md) adds two more tasks. The original click-color recording and scores remain frozen.

**Scope.** One exploratory external task, 32 generated episodes, 30 distinct restored inputs and 128 candidate actions per pass. This checks whether a known visual distinction survives two text encodings. It does not measure full benchmark performance, agent navigation, visual reasoning or transfer of the locked development policy.

The [unchanged upstream task](https://github.com/Farama-Foundation/miniwob-plusplus/blob/9817e4c9618092f2db8962e13690ed718d3f4db8/miniwob/html/miniwob/click-color.html) comes from Farama Foundation's MiniWoB++ at revision 9817e4c9618092f2db8962e13690ed718d3f4db8. The [MIT notice](../evidence/v2/external/LICENSE-MiniWoB.txt) is included. The [stager](../tools/stage_miniwob.py) pins the task, core scripts, styles and license individually. Third-party runtime assets remain outside the release.

## Inclusion and labeling

We chose this task after inspecting its source because it has four unique, unlabeled color boxes and a terminal objective. The local recorder uses every integer from 0 through 31 as a decimal seed string. No screening by result, dropped episodes or seed replacements. The repeated states for seeds 1 and 11 and seeds 2 and 22 retain their original unit weights. These are variants of a single task. There is no new confirmatory split here.

For each seed, reset the real environment with the same random seed for each of four choices. The recorder gets the task's own normalized utterance, including for a visual query. It checks that all four label strings are empty and that each box's inline background matches its data attribute. It clicks each area box in source order and records the terminal raw reward before time scaling. The query swatch, when present, is outside the four-box action contract. Each trial has one forced click, no history, no tools and text only. No screenshot, reward, seed, trace ID or answer is part of the observation. IDs 1–4 always refer to positions within the area.

Both in-app runs returned the same [branch log](../evidence/v2/external/branches.txt) with SHA-256 59de3c3e56b1e238520d41294de8c125c1fc11322b63d2d7edadd6a0a63a8de0. Each row has seed, requested color, four ordered box colors and four ordered raw rewards. The importer derives the correct position from the sole positive reward. Separately it requires the text target to match that color and checks all three negative alternatives. There were 32 positive and 96 negative outcomes per pass.

| Text representation | Distinct inputs | Conflicting groups | Contradictory pairs | Ceiling |
| --- | ---: | ---: | ---: | ---: |
| [IDs and empty box labels](../evidence/v2/external/run/labels.jsonl) | 13 | 7 | 24 | 22/32 |
| [Add backgroundColor](../evidence/v2/external/run/colors.jsonl) | 30 | 0 | 0 | 32/32 |

## Reproduce

~~~sh
python -m blindspot external --out mini-replay
python -m blindspot compare mini-replay/labels.jsonl mini-replay/colors.jsonl --fail-on-new
python -m blindspot explore --before mini-replay/labels.jsonl --after mini-replay/colors.jsonl --out mini.html
~~~

This is offline replay. To repeat the original browser check, stage from a pristine LF checkout at the revision above. Explicitly selecting --fetch instead of --checkout downloads the six public pinned files. No traces are sent.

~~~sh
python tools/stage_miniwob.py --checkout /path/to/miniwob-plusplus --out mini-site
python -m http.server 8463 --bind 127.0.0.1 --directory mini-site
~~~

Open loopback port 8463 in the in-app browser and select **Run all 128 branches** twice. Compare the printed hash and all lines with the release log. Save just the 32 lines, including the final newline, for the external command. This is the upstream HTML environment with programmatic DOM clicks, not a Gymnasium or trained policy run.

