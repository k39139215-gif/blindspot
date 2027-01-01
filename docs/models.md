# Local trial protocol

**Recorded status — NOT_RUN.** The [initial inventory](../evidence/v2/models/inventory.json) found an empty Ollama store and no matching inference processes. The [release check](../evidence/v2/models/inventory-current.json) found the Ollama Python client but no suitable weights in the checked locations and no llama-cpp-python backend. The inventory checks common local stores and configured paths. It cannot rule out a private model elsewhere. No model was downloaded, no provider called and no prompt sent.

The [paired plan](../evidence/v2/models/paired-plan.json) contains the exact prompt text and five seeds. The [offline verification](../evidence/v2/models/replay.json) reports 15 planned calls, 20 planned decision scores, zero observed calls and null measurements. The 1/2 and 2/2 values are analytical ceilings per seed. There is no measured accuracy, invalid-answer rate, effect size or uncertainty estimate for a model.

## Reproduce the plan

~~~sh
python -m blindspot trials
python -m blindspot trials --out my-plan.json
python -m blindspot verify-trials my-plan.json
python tools/model_inventory.py
~~~

The default path emits JSON without loading a model. To opt in to local inference, supply a trusted, already installed **CPU build** of llama-cpp-python, a local single-file text-completion GGUF, its known SHA-256 and the exact approved package version. The following shell variables stand for those locally chosen values. No runtime or weights are bundled.

~~~sh
python -m blindspot trials --model "$GGUF_PATH" --sha256 "$GGUF_SHA256" --runtime-version "$LLAMA_CPP_PYTHON_VERSION" --repeats 5 --out my-trials.json
python -m blindspot verify-trials my-trials.json
~~~

The runner checks the runtime version, file signature and whole-file digest before constructing the engine. It calls the local native binding directly and has no URL, download, cloud or fallback provider path. Use a regular file on a local disk. The command requests zero GPU layers, disables KQV offload, and uses one inference and batch thread. It does not independently attest the runtime build or physical device utilization. Binding compatibility remains unverified with real weights on this machine.

## Trial design

- The only task is the original two-seat **development** example. Results are separate from the field-selection evaluation. Neither held-out cases nor custom traces enter this runner.
- A raw text completion receives a fixed instruction, the exact canonical serialized visible input and an ID suffix. No case name, answer, split, evaluator metadata or representation name is added to the prompt. The evidence includes the prompt text, SHA-256, and the evaluator-only mapping back to decisions.
- Per seed, the two labels-only worlds share one inference. The restored worlds require one inference each. Five repeats therefore plan 15 model calls for 20 scored decisions. Identical prompts reuse one decision, which enforces the single-policy interpretation within each seed. The same seed applies to each representation. Engine state resets before each call. No chat templating, hidden conversation, extra tool use or retries occur.
- Generation uses a 2,048-token context, up to 16 new tokens, temperature 0.2, top-p 0.9, top-k 40 and newline stop. Seeds start at 137. The final stripped answer must be exactly 1A or 1B. A truncated completion, malformed action or inference exception counts as a miss for every affected world. The run logs raw completions, stop reasons, available token usage, elapsed time and exception classes.
- The call order is shuffled per seed with a separate deterministic random stream. Every call records its prompt digest. The evaluator counts both correct, only labels correct, only restored correct, and neither correct. The report summarizes accuracy per seed and restored-minus-labels paired differences with a mean, range and sample standard deviation. This describes decoding variability on one fixed development pair. Repeats share worlds and cannot establish population-level uncertainty or accuracy on other tasks. No model measurement is substituted for an analytical ceiling.
- Provider cost is zero. Local electricity and hardware cost are unmeasured. A plan or a completed run with valid responses exits 0, any failed model calls exit 1, and invalid arguments or preflight failures exit 2. Existing output files are protected against replacement.

## Verification

The [second scorer](../blindspot/trial_replay.py) reuses the fixed prompt contract and reconstructs call order, action validity, failures, paired hits and summary statistics from the raw completions. It checks the declared runtime version against the recorded version and validates the model digest format. It rejects altered prompts, labels and inconsistent measurements. A consistent file alone cannot authenticate the model or prove that inference happened. Retain the trusted weight digest and environment record separately.

~~~sh
python -m blindspot verify-trials evidence/v2/models/paired-plan.json
python -m unittest discover -s tests -p test_models.py -v
python -m unittest discover -s tests -p test_trial_replay.py -v
~~~

The runner and replay tests cover reproducible randomization, inert planning, prompt parity with the public example, version and file pins, preflight failures, preserved evidence, missing or reordered calls, paired seeds and inference failures. [Python 3.12 tests](../evidence/v2/release.txt) and [Python 3.14 tests](../evidence/v2/tests-314.txt) use isolated test doubles where an engine is required. No test-double output appears in model evidence.
