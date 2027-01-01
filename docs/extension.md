# Two additional MiniWoB++ tasks

This exploratory check uses real upstream HTML handlers and a fixed one-click action space. We inspected task source to select two different behaviors, wrote a [local protocol](../evidence/v2/extension/protocol.json) and pinned its SHA-256 before executing either generator. This check is separate from both the sealed workflow experiment and the earlier [click-color run](external.md). The protocol is a local record without a third-party timestamp. No results were used to tune the frozen field policy.

## Coverage and results

| Task and change | Included / attempted | Raw positive / negative per pass | Distinct inputs | Conflicting groups | Contradictory pairs | Ceiling |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| click-button · add exact button text | 71/128 | 144 / 130 | 34 → 65 | 13 → 0 | 39 → 0 | 54/71 → 71/71 |
| click-test-2 · add coordinates | 128/128 | 128 / 128 | 1 → 118 | 0 → 0 | 0 → 0 | 128/128 → 128/128 |

These are generated variants of **two upstream tasks**. All 256 attempted episodes and 530 candidate actions per pass appear in the [raw two-pass recording](../evidence/v2/extension/recording.json). There were no capture errors, seed replacements or reward mismatches. The click-button analysis excluded 41 single-candidate episodes and 16 with multiple valid targets. Their rewards remain in the raw totals. See the [seed-level exclusions and paired changes](../evidence/v2/extension/run/report.json). No new or persistent contradictory pairs appeared in either comparison.

The [button task](https://github.com/Farama-Foundation/miniwob-plusplus/blob/9817e4c9618092f2db8962e13690ed718d3f4db8/miniwob/html/miniwob/click-button.html) asks for a quoted label among mixed page elements. The deliberately lossy input keeps all button positions and drops text. The replacement adds each button's exact text, including case. Text fields and non-button page content are outside this particular decision contract. Multiple buttons can share the requested name. Selecting the first positive would manufacture a single correct answer, so those seeds are excluded.

The [position control](https://github.com/Farama-Foundation/miniwob-plusplus/blob/9817e4c9618092f2db8962e13690ed718d3f4db8/miniwob/html/miniwob/click-test-2.html) asks for ONE while changing both button positions. The base input already has the labels. Adding left and top pixel values makes many inputs distinct. The same first action works for every seed. This is an intentionally easy null check and says nothing about whether a model reads labels. DOM clicks invoke the actual handlers even if buttons overlap. This does not establish physical pointer reachability.

## Recording and replay

Both tasks use Farama Foundation MiniWoB++ revision `9817e4c9618092f2db8962e13690ed718d3f4db8` under the [included MIT notice](../evidence/v2/external/LICENSE-MiniWoB.txt). The [stager](../tools/stage_extension.py) checked all [seven upstream file hashes](../evidence/v2/extension/upstream.txt). Its local page loaded both unchanged tasks in their own frames in the Codex in-app browser. Each candidate was invoked on a fresh state seeded with the same decimal string. The recorder verified the normalized query, projected button values, unique action binding, initial reset and terminal raw outcome before any time scaling. Each seed from 0 through 127 has unit weight when eligible. Repeated states are retained.

Each action is a one-based index into the ordered buttons under #area. Both views include the exact task, click selectors, text-only modality, empty history and an empty tools array. Seeds, rewards and case names stay outside the input. No screenshots, additional page reads, model calls, task navigation or Gymnasium runner are involved.

Both passes produced the same SHA-256 of the compact episode array, `4f98827e0685a227914724d8ffb9a22f4a8519d4701a6a306d64433dede02aef`. The [independent checker](../tools/check_external.py) derives the winning ID from the requested text, checks all rewards including negatives, recomputes inclusion and compares the entire traces. It groups nested input objects directly and exhaustively enumerates contradictory pairs. Its [output](../evidence/v2/external-check.json) covers 658 branch slots across the three tasks, including the 128 click-color branches. These totals count candidate actions once across repeated passes.

~~~sh
python -m blindspot extension --check
python -m blindspot extension --json
python -m blindspot extension --out mini-extra
python -m blindspot compare mini-extra/click-button-before.jsonl mini-extra/click-button-after.jsonl --fail-on-new
python tools/check_external.py
~~~

These commands are offline. For a new browser capture, stage from a clean upstream checkout with LF bytes or explicitly substitute --fetch for --checkout and its path to download the seven pinned files. Use an empty output path.

~~~sh
python tools/stage_extension.py --checkout /path/to/miniwob-plusplus --out mini-extension-site
python -m http.server 8476 --bind 127.0.0.1 --directory mini-extension-site
~~~

Open loopback port 8476 in the in-app browser, choose **Run both passes**, then **Save raw outcomes**. In a new directory, place the saved file under the name recording.json alongside a byte-identical copy of protocol.json. Run `python -m blindspot extension /path/to/new-directory --out new-comparison`. The browser user agent is recorded separately from the episode hashes. A changed branch digest or unequal repeat stops replay. Keep any divergent captures separately for investigation.
