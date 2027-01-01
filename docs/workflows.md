# Local workflow cohort

These four small in-memory applications model transactional choices. They are synthetic, reproducible fixtures released under this project's MIT license. They contain no customer data or imported benchmark tasks. There are no external accounts, network calls or real purchases. The workflows do not measure production error rates.

## What counts as a decision

Each app creates a job, reserves funds, and executes zero to three preceding operations. The receipts form a history of two to five events. At the next boundary the agent must pick one of two stable tokens, `slot-k` or `slot-v`. Those tokens map directly to button IDs. The actions available to answer the question include disabled choices, which the app can reject. Available input is text only. The translation desk supplies a language through an explicit tool observation. No screenshot, further tool action, clarification, or retry is available at this boundary.

Each of 16 main pairs swaps two offers or their properties. The task, prior receipts, tool observations, offered action IDs, labels, action bindings and page byte lengths remain fixed across those siblings. The first world's correct slot is balanced within each family. The controls are separate trials. Counts below are in pairs, each represented by two equally weighted decisions.

| Family | State pairs | Controls | Decision stages | Effects |
| --- | ---: | ---: | --- | --- |
| Parcel dispatch | 4 | 2 | Pack, frank, book, release | Capacity check, stamp debit, carrier charge, cold-chain handoff |
| Editorial revision | 4 | 2 | Merge, license, translate, publish | Revision advancement, rights debit, language staging, verified citation union |
| Venue scheduling | 4 | 1 | Reserve, equip, staff, permit | Seat allocation, accessibility kit, setup timing, permit deadline |
| Microgrid dispatch | 4 | 1 | Discharge, generate, route, sell | Energy reserve, carbon debit calculation, feeder load, sale proceeds |
| **Total** | **16** | **6** | **44 decision rows** | **88 candidate transactions** |

The control conditions repeat an identical observation, change an irrelevant border, change the requested priority, change the language returned by a tool, change the accessibility request in history, or exchange buyer names. Only repeated inputs and decoration retain identical answers. Selecting a different service for a different priority is legitimate. Ignoring task, tool or history differences would conflate separate decisions.

## Outcome evidence

The [workflow engine](../blindspot/workflows.py) produces data through three separate functions.

1. `open_decision` replays the job up to a pending operation. Earlier operations use fixed commands and their outcomes must satisfy their own postconditions before proceeding.
2. `execute` branches on a deep copy. A hard rejection returns an unchanged state. A commit updates the business record and ledger, appends a receipt, and consumes the pending choice. All effects remain local to that branch.
3. `meets_goal` checks the materialized state against the original constraints without consulting page markup or an expected ID. Both candidate branches run. Exactly one must satisfy the task. The outcomes and full before/after states remain evaluator-only evidence.

Of the **88** branches, **44** satisfied their goal, **36** committed an undesirable effect, and **8** were rejected. For example, both couriers accept payment. The cheaper service arrives at 19:00, after the 17:00 deadline. The more expensive service arrives at 16:00. A separate control makes the budget the deciding condition. An accepted action alone does not imply success.

Run from the project root with Python 3.10 or newer.

~~~sh
python -B -m unittest discover -s tests -p test_workflows.py -v
~~~

The [independent checks](../tests/test_workflows.py) verify visible cues against separate task-specific predicates, inspect action mappings, compare sibling channel changes, replay all branches, check prior effects, and verify that a changed committed value affects success. The seven checks ran on Python 3.12.10 and 3.14.0. To inspect one branch locally, run this in a Python shell from the same folder.

~~~python
from blindspot.workflows import execute, meets_goal, open_decision

family, state, visible = open_decision("book", 0)
for action in visible["actions"]:
    after, reason = execute(state, action["id"])
    print(action["id"], reason, after["record"]["eta"], meets_goal(state, after))
~~~

## Scope and overlap

These are separate decisions along a known successful prefix. An incorrect choice at one stage does not propagate into subsequent trials. A full trajectory completion rate would require running a policy through the sequence and retaining its actual earlier mistakes. There is no such claim here.

The workflow author had the previous development discussion in context and knew the shared two-button fixture contract. The four business domains are new. They intentionally use familiar HTML conventions such as labels, disabled state and nearby text, as well as other semantic markup. The application labels come from transaction outcomes with an additional independently implemented page-cue check. Both checks were authored within this project. They do not constitute third-party adjudication. No v0.2 field policy or held-out score was queried during workflow authoring. The code and evidence were frozen before the evaluation run. The sample is small and targeted. Reusing it for tuning would require another untouched evaluation split.
