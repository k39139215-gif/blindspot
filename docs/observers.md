# What each observer received

The [frozen development source](../evidence/run/source.jsonl) contains 124 rows and 116 distinct documents. All runs preserve the original instruction, ordered choose-by-ID vocabulary and target binding, modalities, history and tool observations. Two rows include prior history and two include a planner observation. No screenshots, further actions, live tools or follow-up questions were supplied. One control changes the modality declaration. Each observation is a component return value placed in this explicit Blindspot envelope. No production agent prompt or end-to-end success rate is implied.

The [adapter](../blindspot/integrations.py) rejects other fixture sources by SHA-256. The [independent check](../tools/check_recordings.py) recomputes grouping and verifies the ordered contract and answers against the source. Removing the Rust numeric telemetry or the converter length counters left the totals unchanged. All four recordings have zero control conflicts. See the [results](../evidence/v2/recordings.json).

| Development recording | Captured twice | Distinct | Conflicts | Ceiling |
| --- | ---: | ---: | ---: | ---: |
| [Rust pruner](../evidence/v2/integrations/rust.json) | 124/124 | 76 | 46 | 78/124 |
| [Browser Use, declared Markdownify](../evidence/v2/integrations/browser-use-declared.json) | 124/124 | 79 | 43 | 81/124 |
| [Browser Use, local Markdownify](../evidence/v2/integrations/browser-use.json) | 124/124 | 79 | 43 | 81/124 |
| [Playwright serializer](../evidence/v2/integrations/playwright-component.json) | 124/124 | 90 | 32 | 92/124 |
| [Playwright Python locator](../evidence/v2/integrations/playwright.json) | 0/124 | — | — | NOT_RUN |

### What ran again for the release

The [recapture record](../evidence/v2/integrations/recapture.json) records new runs on the same development documents. All four JSONLs matched the first captures byte for byte. The Rust harness reran under the Windows GNU toolchain with Cargo and rustc 1.101.0 after an initial Linux build failed with I/O errors. Both Browser Use conversion configurations ran twice. The in-app Playwright component ran twice and reproduced the original raw recording as well as the scored rows. The two Markdownify configurations are a dependency check on the same converter.

The [release install test](../evidence/v2/release.txt) calls the installed Python pruner directly when the verifier receives `--aerobrowse`. Inside the clean virtual environment the other observers use the saved recordings. Those CLI checks are offline replay. The Python async locator requires a separate authorized browser handoff and remains unavailable.

### Offline replay

Run from an extracted source archive. Each command checks content, source identity, pins, target bindings and recorded scores without importing any upstream component. A matching manifest shows internal consistency. It does not independently authenticate the recorder.

~~~sh
python -m blindspot capture rust --replay evidence/v2/integrations
python -m blindspot capture browser-use --replay evidence/v2/integrations
python -m blindspot capture browser-use-declared --replay evidence/v2/integrations
python -m blindspot capture playwright-component --replay evidence/v2/integrations
python tools/check_recordings.py
~~~

## AeroBrowse

The Python observer remains separately pinned as documented in [method.md](method.md). The Rust 0.2.0 run used [the upstream pruner](https://github.com/k39139215-gif/aerobrowse/blob/7cf2888cba0e82c3964475939b78fb93861052e8/rust_core/src/pruner.rs) copied into a disposable harness. It used the [Cargo lock](../evidence/v2/integrations/Cargo.lock.txt), empty base URL and two calls over the entire fixture list. It captured the complete serialized PrunedResult. All 124 native numeric maps agreed with target document order, tag, label, link and input type. The fixture choices retain their original IDs, including the binding control. Matching aggregate scores do not establish that the Python and Rust representations are identical. Rebuilding needs Cargo, rustc and the locked crates already cached. No changes to the upstream tree are required.

~~~sh
python -m blindspot capture rust --checkout /path/to/aerobrowse --out rust-capture
~~~

## Browser Use

The [0.13.8 source](https://github.com/browser-use/browser-use/blob/2e32d260341fae39c80bc8529ec174bad91e7672/browser_use/dom/markdown_extractor.py) is verified in full before compiling just its two pure conversion functions. The local package import lacked cdp_use. HTML goes directly to convert_html_to_markdown with extract_images disabled. This skips the DOM service and its upstream cleaning. The complete return tuple includes numeric counters and the Markdown can contain stylesheet text. The converter supplies no native action map. The separate fixture action list remains visible.

The initial run used Markdownify 1.2.3. A second isolated run used the checkout's declared 1.2.2. The JSONLs match byte for byte. For either setup use beautifulsoup4 4.14.3, soupsieve 2.8.3, six 1.17.0 and typing-extensions 4.15.0. The recorded dependency match flag concerns Markdownify alone. Other Browser Use package dependencies were outside this conversion.

~~~sh
python -m blindspot capture browser-use-declared --checkout /path/to/browser-use --out converter-capture
python -m blindspot capture browser-use --checkout /path/to/browser-use --out alternate-converter-capture
~~~

Use separate Python environments with the matching Markdownify version for these two commands.

## Playwright

The real development capture runs the installed playwright-core 1.62.0 **InjectedScript.ariaSnapshot** implementation in an 800 × 400 local document frame. The [stager](../blindspot/aria.py) extracts its exact generated JavaScript from a byte-pinned installed coreBundle.js. A temporary script element removes itself before measurement. DOM equality is checked against the original document before and after serialization. The recorder reads the document element in default mode without boxes. Each pass returns the complete YAML plus separate verifier-only HTML hash and DOM target order. The agent sees the YAML and fixture envelope. Only the two-pass raw recording and scored rows ship here. No upstream browser library is bundled.

The host was the Codex in-app browser whose user agent reported Chrome 159.0.0.0. This was a main-world component invocation. The separate Python async Locator.aria_snapshot adapter requires preloaded authorized document locators and Chromium 151.0.7922.34. The installed Python API was present but those locators were unavailable. There is no claim of Python transport parity or parity with that Chromium build. A generic in-app DOM snapshot is never substituted.

Rebuild a fresh observation from the included [raw recording](../evidence/v2/integrations/aria-recording.json) offline with the first command. The optional last two commands stage a recapture from a matching local Playwright installation.

~~~sh
python -m blindspot capture playwright-component --recording evidence/v2/integrations/aria-recording.json --out aria-replay
python -m blindspot capture playwright-component --out aria-site
python -m http.server 8464 --bind 127.0.0.1 --directory aria-site
~~~

Use the in-app browser on loopback port 8464. Select **Capture 124 documents twice**, then **Save recording**. Pass the saved JSON to the first command with a fresh output directory. Keep the staging directory local. For a separate environment with authorized Python locators, await blindspot.integrations.export_playwright(source_path, locators_by_html_sha256, output_path) and replay the recording with the playwright kind. The adapter does no navigation.

