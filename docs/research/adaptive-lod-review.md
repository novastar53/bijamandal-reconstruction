# Adaptive geometry LOD production review

The opt-in viewer supports the approved v10.9e H1, H2 and H3 web models. It starts each review session with full detail. The Display panel's Adaptive geometry detail control enables distance-based replacements in this review build. The standard and Pages build modes omit the proxy assets. The approval gate, release catalogue, dimensions and production GLBs are unchanged. [Issue #29](https://github.com/novastar53/bijamandal-reconstruction/issues/29) · [Authoritative architecture](primary-architecture-baseline.md)

## Geometry and load strategy

H1 and H2 use geometry-only simplifications of repeated shrine and jaṅghā ornaments from their own frozen models. H3 reuses the accepted compatibility-tested pack. Single primitives must retain their bounds within 0.01 mm and the same vertex attributes. The bounds, surface-error record, per-template placement roster, GLB bytes and source checksum are recorded for each pack. The base, cardinal composition, structure and crown continue to use approved geometry at every distance. [H1 surface samples](../../geometry/verification/adaptive-lod-review/h1-surface-distance.json) · [H2 surface samples](../../geometry/verification/adaptive-lod-review/h2-surface-distance.json) · [Earlier H3 study](distance-dependent-geometry-lod-v10.9e.md)

| Hypothesis | Templates / placements in pack | Pack bytes | Largest sampled error |
| --- | ---: | ---: | ---: |
| H1 | 56 / 308 | 5,468,092 | 2.901 mm |
| H2 | 58 / 316 | 5,778,824 | 2.758 mm |
| H3 | 73 / 376 | 7,158,912 | 6.082 mm |

The viewer requests the proxy and its mapping only after the user opts in and the sampled screen error crosses 0.18 pixels. The error estimate uses the maximum of the two directional samples with a 10% guard. Distance and field of view determine the perspective estimate, and zoom determines the orthographic estimate. Full detail returns above 0.30 pixels and is forced in sections and elevation comparison. The sample-based error estimate applies to the measured geometry. The viewer retains its current state between thresholds.

One scene holds the existing layers, transforms, materials and instanced batches. A batch changes only when every source placement in it points to the same proxy. The browser validates the original checksum before exposing the control and validates both proxy downloads before swapping. It keeps the decoded originals for immediate near-view recovery. The render loop releases inactive GPU buffers after a handoff and reuses the one decoded proxy while the feature stays enabled. Turning it off or switching models releases that proxy. An aborted or invalid download leaves the approved model active. Turning the control off and back on retries after a failure.

## Browser verification

Chrome 158 with ANGLE Metal on an Apple M3 Pro rendered the compiled candidate at 1280 × 900. The suite measured five approach and retreat cycles per hypothesis. Every hypothesis used one pack request during its five cycles. The suite verified steady far-buffer totals, full-detail restoration, both projections, material and shadow rendering, layers, section and comparison views. A 503 response, invalid bytes and a delayed reply after a model change were exercised. Earlier model selections did not expose the control. [Compiled viewer results](../../geometry/verification/adaptive-lod-review/adaptive-lod-browser.json)

| Distant view | Original → proxy submitted triangles | Draws | Original → proxy resident buffers | Highest repeated transition buffers |
| --- | ---: | ---: | ---: | ---: |
| H1 | 23,623,886 → 17,622,574 | 232 | 98.79 → 83.04 MiB | 102.25 MiB |
| H2 | 23,890,710 → 17,606,926 | 232 | 100.12 → 83.43 MiB | 104.45 MiB |
| H3 | 28,431,366 → 20,797,054 | 250 | 117.98 → 96.78 MiB | 123.18 MiB |

The transition peaks describe the tested close-up and distant poses. Buffer totals count tracked WebGL allocations and exclude driver overhead and retained CPU-side geometry. The separate H3 timing trial measured 14.57 → 12.71 ms median direct GPU time. Orbit intervals in that trial remained near 16.7 ms. Physical mobile performance remains unverified. [H3 timing trials](../../geometry/verification/geometry-lod-v10.9e/performance.json)

## Reproduce the review build

Restore the exact v10.9e Pages tar into the checkout's `viewer` directory and verify its nine files against [the production ledger](../v10.9e-production-models.sha256). Reproduce H3 from the accepted study assets using the [previous compatibility procedure](distance-dependent-geometry-lod-v10.9e.md), with the resulting pack and distance audit in `REVIEW/h3`. Use the repository's Python geometry environment with `rtree` for the distance checks. [Production Release](https://github.com/novastar53/bijamandal-reconstruction/releases/tag/v10.9e)

~~~sh
for h in h1 h2; do
  node scripts/prepare-v109e-lod.mjs "$h" "viewer/generated/v10.9e-$h.glb" "REVIEW/$h"
  python scripts/measure-h3-lod-surface.py "REVIEW/$h"
done
node scripts/stage-adaptive-lod.mjs REVIEW viewer/generated/adaptive-lod viewer/adaptive-lod-catalogue.json
npm run build -- --mode lod-review
node scripts/verify-adaptive-lod.mjs REVIEW/browser
~~~

Compare the generated declaration with [the reviewed checksums](../../viewer/adaptive-lod-catalogue.json). The uploadable candidate remains a separate build for review.
