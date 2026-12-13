# Adaptive geometry LOD on frozen v10.9e H3

The H3 research viewer uses the approved v10.9e web GLB and the existing experimental proxy pack. The compatibility script verifies both source GLB hashes, then compares decoded attributes, oriented triangle indices and world transforms for all 73 candidate templates and 376 placements. A cyclic index rotation within a triangle preserves its winding. All compared geometry and placements matched. The previous nearest-surface measurements therefore still apply to those candidates. The four new cardinal entrance and shrine compositions use the approved geometry at every distance. [Compatibility audit](../../geometry/verification/geometry-lod-v10.9e/v10.9e-lod-compatibility.json) · [Baseline](https://github.com/novastar53/bijamandal-reconstruction/blob/main/docs/research/primary-architecture-baseline.md) · [Issue #29](https://github.com/novastar53/bijamandal-reconstruction/issues/29)

## Hardware and visual checks

Chrome 158 with ANGLE Metal on the Apple M3 Pro rendered the full perspective orbit at 1280 × 900, DPR 1 and in architectural clay. Four randomized pairs contributed 90 measured frames per mode per pair. All 720 direct GPU queries resolved without disjoint samples. [Statistics and paired trials](../../geometry/verification/geometry-lod-v10.9e/performance.json) · [Raw frame data](../../geometry/verification/geometry-lod-v10.9e/frame-timings.csv.gz)

| Timing | Approved median | Shared proxy median | Approved p95 | Shared proxy p95 | Approved p99 | Shared proxy p99 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Frame interval | 16.67 ms | 16.65 ms | 17.60 ms | 18.16 ms | 18.32 ms | 18.70 ms |
| Direct GPU time | 14.57 ms | 12.71 ms | 18.08 ms | 15.49 ms | 18.99 ms | 16.25 ms |
| CPU draw submission | 1.06 ms | 1.46 ms | 1.91 ms | 2.17 ms | 2.39 ms | 2.57 ms |

The distant view uses 250 draws in both modes and submits 28,431,366 triangles with the approved geometry and 20,797,054 triangles with the shared proxy. The viewer replaces geometry in 69 existing draws covering 312 placements. It retains full-detail geometry for 64 pediment placements to preserve their instanced batches. Direct GPU time fell by about 13% at the median. Frame intervals stayed near the display cadence and tail intervals increased slightly. [Browser state audit](../../geometry/verification/geometry-lod-v10.9e/runtime-checks.json)

The orthographic and perspective distance tests exercised both hysteresis thresholds, zoom recovery, Jaṅghā detail and Refined kūṭastambhas toggles, and the shadow pass. The original geometry is forced when a section or research mode is active. Eight matched front and oblique pairs across all four stone and clay presets have identical thresholded silhouettes at a 145 m viewing span. The mean absolute RGB difference on the visible union is 0.038 to 0.070 out of 255. At most 0.171% of visible pixels changed by more than 12 in any channel. Those bounds describe these matched frames. [Comparison plate](../figures/h3-lod-v10.9e-stone-presets.webp) · [Image measurements](../../geometry/verification/geometry-lod-v10.9e/views.json)

## Buffer residency

| Distant view | Approved | First proxy draw with both geometries | Proxy after release |
| --- | ---: | ---: | ---: |
| Clay | 117.98 MiB | 138.50 MiB | 96.78 MiB |
| Weathered sandstone with shadows | 154.98 MiB | 175.50 MiB | 133.78 MiB |

These totals count tracked WebGL geometry buffers, texture allocations and render targets. The test covers one M3 Pro and leaves physical mobile performance unmeasured. The geometry replacement remains independent of production. [Transition audit](../../geometry/verification/geometry-lod-v10.9e/runtime-checks.json)

## Reproduction

Use the existing follow-up pack and its surface-distance report, plus the approved H3 GLBs for v10.8d and v10.9e. Obtain the study pack using the [earlier procedure](distance-dependent-geometry-lod-followup.md). The rerun can omit the retired standalone v10.8d proxy when benchmarking the repinned pack.

~~~sh
node scripts/repin-h3-lod-v10.9e.mjs V108D_H3 V109E_H3 EARLIER_STUDY REVIEW_DIR
BIJAMANDAL_LOD_PAIRS=4 BIJAMANDAL_LOD_FRAMES=90 BIJAMANDAL_CHROMIUM=/path/to/chrome node scripts/benchmark-h3-lod-followup.mjs V109E_H3 - REVIEW_DIR
python scripts/summarize-h3-lod-followup.py REVIEW_DIR
~~~
