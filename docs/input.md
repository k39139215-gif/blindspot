# Recording a single decision

Use one UTF-8 JSON object per line, with at least one decision in the file. Blank lines are ignored. An initial UTF-8 byte order mark is accepted. Start with [the seat example](../examples/seats.jsonl) and its [restored version](../examples/seats-restored.jsonl).

~~~sh
python -m blindspot audit examples/seats.jsonl --json
python -m blindspot audit examples/seats-restored.jsonl --max-conflicts 0
~~~

## A worked example

Save these two lines as `weighted.jsonl`. Three observations of the first state and one of the second give the best fixed choice, `A`, a score of **3/4**. Both rows expose the same input.

~~~jsonl
{"case":"page-1","weight":3,"correct":"A","input":{"task":"Pick the available slot","history":[],"actions":[{"id":"A","operation":"choose","target":"09:00"},{"id":"B","operation":"choose","target":"11:00"}],"modalities":["text"],"tools":[],"observation":["09:00","11:00"]}}
{"case":"page-2","weight":1,"correct":"B","input":{"task":"Pick the available slot","history":[],"actions":[{"id":"A","operation":"choose","target":"09:00"},{"id":"B","operation":"choose","target":"11:00"}],"modalities":["text"],"tools":[],"observation":["09:00","11:00"]}}
~~~

~~~sh
python -m blindspot audit weighted.jsonl --html weighted.html
~~~

## Row fields

Only the contents of `input` determine whether two records match. Capture everything available at the instant of choice. Obtain the correct action separately from a trusted source, such as the reservation inventory before the page was serialized.

| Field | Required | Contract |
| --- | --- | --- |
| `case` | Yes | A unique nonblank string identifying this row in the file. |
| `input` | Yes | The full visible input object described below. |
| `correct` | Yes | A single string exactly matching a visible action ID. |
| `weight` | No | An integer from 1 to 9,007,199,254,740,991, default 1. Use observed counts or explicitly document a synthetic distribution. |
| `family` | No | A nonblank string for analysis. Rows in different families can collide. |
| `meta` | No | An object containing private evaluation context such as the fixture path or annotation source. |

Unknown row fields are rejected, as are duplicate JSON keys at any depth, invalid JSON numbers such as `NaN`, and repeated case IDs. Invalid rows stop the audit. The diagnostic includes the file line number.

## Complete visible input

All six fields below are required. Extra keys inside `input` participate in equality, including the details inside action objects. Include additional instructions, tool definitions, URLs and any other visible state here.

| Field | Contract |
| --- | --- |
| `task` | A nonblank string with the exact task. |
| `history` | An ordered array of all visible prior messages, actions and results. Use `[]` for no history. |
| `actions` | An ordered array of objects. Each requires nonblank string fields `id`, `operation` and `target`. IDs must be unique within this decision. Preserve visible arguments and bindings. |
| `modalities` | A nonempty array of distinct nonblank strings listing the available channels, such as `["text","image"]`. |
| `tools` | An ordered array of tool observations available at this step. Use `[]` when absent. |
| `observation` | Any JSON value containing the actual sensor input, including material from all channels. Use `null` only for an explicitly empty observation. |

Use one accepted action per world, with no equivalent aliases. Blindspot rejects exact duplicate action definitions after removing the ID. Check semantic equivalence yourself, since different strings can still refer to the same operation. Map each ID consistently to the command the agent can issue. Include only the target reference it sees, leaving hidden implementation details in `meta`. If multiple different actions can succeed, this scoring rule does not apply.

Blindspot compares decoded JSON objects independently of key order. Array order, blank characters inside strings, capitalization, Unicode code points, missing versus explicit null values and JSON number spellings all matter. For instance, `1` and `1.0` differ. If the agent receives a serialized prompt whose object order or formatting matters, store the exact prompt as a string. Use a consistent lossless representation of any visible images. A filename alone cannot establish that two images were identical. The auditor never fetches external content.

## Leakage and hidden information

A unique run ID can let an ideal lookup table distinguish the rows while revealing nothing useful about availability. Keep private trace IDs under `meta`. If the agent actually saw an ID, preserve it in the original measurement. To test the effect, add a different `trace_id` string to each `input` in the worked example and rerun the audit.

~~~sh
python -m blindspot audit weighted.jsonl --probe trace_id --json
~~~

The complete input then permits 4/4. The diagnostic omits only that extra field and returns 3/4. This difference warrants inspection. It cannot determine whether the field is a leak or genuine context. The probe accepts one extra direct key of `input` present in at least one row. It leaves the original audit and its gate unchanged.

For a proposed fix, regenerate observations from the same states while preserving task, correct actions, weights and all other channels. Audit the complete rows again. A higher ceiling means more states can be distinguished on this sample. Verify that the distinction can be derived at decision time without access to the answer.

## Compare a proposed replacement

~~~sh
python -m blindspot compare examples/seats.jsonl examples/seats-restored.jsonl --fail-on-new --json
~~~

Rows are matched by `case` regardless of file order. Both files must have the same case IDs. Each decision must retain its weight, correct answer and every input key except `observation`. Evaluator metadata can change. If an experiment changes the action contract or decision history, report separate audits instead.

The before and after scores are weighted. Pair counts are unweighted. An unordered pair of different case IDs is contradictory when the answers differ and the inputs match. A resolved pair stops colliding, a persistent pair collides in both files, and a new pair collides only after the change. For three identical inputs with answers A, A and B there are two contradictory case pairs in one conflicting group. Each changed group gets one example in JSON. `--fail-on-new` exits 1 on any new pair, even if the total ceiling improves.

## Reports and automation

### Interactive trace explorer

~~~sh
python -m blindspot explore
python -m blindspot explore --before examples/seats.jsonl --after examples/seats-restored.jsonl --out local.html
~~~

Open the local HTML file. **Import JSONL** accepts files and pasted text. A single file is compared to itself. Use the second input to test a replacement. **Replay checks** reparses all rows, validates case matching and recomputes groups and pair changes. For bundled or command-line embedded data it also checks the Python scores. Browser imports never contact a Python server. The explorer accepts up to 500 rows, 4 MiB per trace and under 100 levels of nesting. Larger inputs belong in the audit and compare commands.

The sidebar includes every contradictory pair, even when more than two rows share an input. Optional metadata keys `meta.pair` (shared string on two rows) and `meta.control` (true on both) mark controls. Otherwise adjacent unpaired rows are offered for visual inspection. This display convention never affects grouping. Use **Choose any two worlds** to make a manual comparison. Field paths identify differing values. Inspect the complete input to see long values, history, available modalities, tool observations and exact action targets. Differences alone cannot prove which signal is useful.

Only built-in documents are displayed as sandboxed, noninteractive previews with layout adjustments to fit the available width. Imported markup stays literal. **Export pair JSONL** saves the selected representation, including any private metadata. **Export reduced repro** is available on owned conflicts with verified reductions. Its JSON contains both reduced HTML strings and the original sensor witnesses. The CLI shrink command writes separate HTML and JSONL files. Arbitrary imports cannot be safely reduced without their decision oracle. Reports generated with trace paths include the full rows, including private metadata. Keep them local until reviewed.

### Static reports

`--html PATH` writes a standalone witness report alongside terminal or JSON output. Choose a different path from the input file.

The terminal prints up to four conflicting groups by default. `--limit N` adjusts that display. `--json` writes all conflicts to stdout. The `result` object contains row count, distinct input count, best achievable weight, total weight, lost weight, conflict count and witnesses. Each conflict includes the canonical input as the string `input_json`, weighted counts by action, lost weight and member records. Reports can contain the full observed content. Review before sharing.

| Exit | Meaning |
| --- | --- |
| 0 | Valid audit. With `--max-conflicts N`, at most N input groups conflict. |
| 1 | The count of conflicting groups exceeds that threshold. |
| 2 | Invalid input, argument or file access error. |

Within each exact group, a policy forced to pick one action without another observation can earn at most the largest label weight. Sum those maxima and divide by total weight. This empirical ceiling says nothing about performance on unseen states. An agent allowed to ask a question, inspect the page again or try another action may gain information unavailable at this boundary. Incomplete traces and incorrect labels can also create apparent collisions. Inspect witnesses before attributing them to a representation.
