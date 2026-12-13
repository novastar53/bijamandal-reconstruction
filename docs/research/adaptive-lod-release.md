# Adaptive LOD release for v10.9e

The public viewer starts with the checksum-approved architecture. Adaptive geometry detail in Display is optional and off by default on each new page load. Enabled distant views load a geometry-only pack lazily for v10.9e H1–H3. Close views, sections and elevation comparison use the approved originals. Earlier releases or local GLBs use their existing geometry. [Research and geometry tests](adaptive-lod-review.md)

The permanent Release has six separately verified assets and an archive manifest. The manifest pins the reviewed runtime commit, architectural source commit, each source GLB digest, and the matching pack and mapping digests. All seven files were independently redownloaded and compared byte for byte. The Pages workflow downloads the six geometry assets only for a model-inclusive build under the existing approval gate. It validates the source associations at staging and verifies both the nine active original GLBs and the six proxy assets in the emitted build. [Permanent archive](https://github.com/novastar53/bijamandal-reconstruction/releases/tag/adaptive-lod-v10.9e) · [Archive manifest](../v10.9e-adaptive-lod-release.json)

A graphics-context loss cancels any pending proxy load, returns the scene to the original buffers and resets the opt-in. After restoration the viewer draws the approved geometry and allows the user to enable adaptive detail again. The browser candidate passed a real context-loss and restoration exercise, a run with optional GPU timer queries unavailable, failed and corrupt proxy responses, and late responses after a model change. It rendered all nine active and fourteen restored archived models. The retained checksum continuity tests passed. Physical mobile performance remains unverified. [Candidate browser results](../../geometry/verification/adaptive-lod-release/candidate-browser.json)

## Live verification

The gated Pages run published the optional build at `b04bae6f52efa5a9731be5b465930a2cef05d5a8`. Independent downloads matched the recorded hashes for all nine active GLBs and all six optional proxy assets. The viewer also served the exact fourteen-model archive manifest. Live browser tests rendered every active model and every restored archive, and the latter opened in the normal local-file viewer with the distance control unavailable. The browser tests repeated the perspective, orthographic, section, comparison, material, layer, failure and WebGL context recovery checks. [Pages run](https://github.com/novastar53/bijamandal-reconstruction/actions/runs/49162915907) · [Served checksums](../../geometry/verification/adaptive-lod-release/live-served-checksums.json) · [Live browser evidence](../../geometry/verification/adaptive-lod-release/live-browser.json)

Chrome 158 on Apple M3 Pro began each candidate with approved full detail and transferred no proxy before the user enabled the control and crossed the distance threshold. The first eligible switch fetched one GLB and one small JSON mapping. The table records browser transfer sizes including headers, compressed at delivery. Activation measures the first distance-triggered switch through the proxy draw. The buffers count tracked WebGL geometry only. There were five repeated transitions per hypothesis, and no further proxy requests were required during those transitions.

| Hypothesis | Optional transfer | First distance activation | Approved → proxy tracked buffers | Highest repeated transition buffers |
| --- | ---: | ---: | ---: | ---: |
| H1 | 4.32 MB | 0.82 s | 98.79 → 83.04 MiB | 102.25 MiB |
| H2 | 4.57 MB | 0.92 s | 100.12 → 83.43 MiB | 104.45 MiB |
| H3 | 5.68 MB | 0.97 s | 117.98 → 96.78 MiB | 123.18 MiB |

These first-use observations include CDN delivery under disabled browser caching. Transition peaks describe the tested poses. The default model requests still use the same approved GLB bytes. Physical mobile performance remains unverified.
