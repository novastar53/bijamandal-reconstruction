# H3 LOD follow-up — shared meshes and hardware timing

The v10.8d H3 GLB remains the approved model. The accepted experimental derivative supplies a geometry-only pack. The study holds one temple scene and replaces indexed geometry on existing draws while retaining transforms, materials and layers. It uploads the incoming buffers for one rendered frame, then releases the outgoing geometry after checking for live geometry or shared attributes. On this test model the release did not need to protect any shared outgoing attributes. The code and pack are local research entry points. [Issue #29](https://github.com/novastar53/bijamandal-reconstruction/issues/29) · [Initial H3 trial](distance-dependent-geometry-lod.md)

## Hardware timing

Chrome 158.0.8127.108 on macOS 26.2, Apple M3 Pro with ANGLE Metal, rendered a 1280 × 900 canvas at DPR 1. Ten paired blocks used a seeded randomized, balanced order. Both variants within a block used the same orbit start and direction. Each variant received 30 warm-up frames and 180 measured frames per block. Direct elapsed GPU time wraps each Three.js draw with WebGL2 timer queries. The case uses perspective, architectural clay, and a full-building view. All 3,600 queries completed without disjoint samples. [Paired summaries and raw data](../../geometry/verification/geometry-lod-followup/)

| Metric | Approved median | Shared LOD median | Approved p95 | Shared LOD p95 | Approved p99 | Shared LOD p99 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Frame interval, ms | 16.67 | 16.67 | 17.74 | 17.90 | 18.42 | 18.44 |
| Direct GPU elapsed, ms | 13.95 | 12.12 | 17.43 | 15.33 | 19.13 | 16.56 |
| CPU draw submission, ms | 1.23 | 1.14 | 2.05 | 1.89 | 2.64 | 2.18 |

Every paired block had a lower GPU median with the shared LOD. The pooled GPU median fell 13.2%. Browser-scheduled frame intervals stayed near 60 Hz with nearly identical tails. The first study's 68.6 ms outlier inflated the reported mean difference. Its 20-frame medians were 16.45 ms for the original and 16.60 ms for the complete proxy. Neither interval test demonstrates a visible increase in redraw rate on this machine. Mobile performance and other GPU and display combinations are unverified.

## Geometry and draw calls

| Fixed full H3 framing | Approved | Separate experimental GLB | Shared mesh experiment |
| --- | ---: | ---: | ---: |
| Submitted triangles | 26,488,366 | 18,228,838 | 18,854,054 |
| Draw calls | 246 | 248 | 246 |
| Original placements improved by the pack | — | 376 | 312 |

The two added draws came from the pratiratha pediment rim and relief. Both were 32-instance batches in the original. The separate proxy splits each into 8 and 24 instances because the original GLB templates acquired different simplified meshes. The shared study preserves both approved 32-instance batches. For 69 compatible draws, it swaps the geometry in place. This leaves 64 pediment placements at full detail and reduces submitted triangles by 28.8% with the original batch count. [Batch census and placement inventory](../../geometry/verification/geometry-lod-followup/runtime-checks.json)

The pack is 7,158,912 bytes in addition to the 42,604,196-byte approved GLB. Decoded geometry arrays total 117.06 MiB for the original and 138.05 MiB for original plus pack, counting backing buffers once. The shared trial loads the approved model first, so these results do not imply a shorter initial load.

## Surface and screen error

The test samples 70,080 surface points and vertices in each direction across 73 candidates, with exact nearest-point queries against the opposing triangles. Distances are converted to world metres with each template's largest placement scale. Both distributions include the four templates held at full detail in the shared viewer.

| Sample direction | p95 | p99 | Maximum sampled |
| --- | ---: | ---: | ---: |
| Approved to proxy | 0.189 mm | 0.466 mm | 6.082 mm |
| Proxy to approved | 0.178 mm | 0.499 mm | 3.855 mm |

The switch estimates projected error in physical screen pixels using the maximum sampled distance with a 10% guard. It uses the camera scale for orthographic views and conservative near-depth and off-axis bounds in perspective. Enter proxy below 0.18 px and return to original above 0.30 px. Within that band the current state persists. This is an experimental guard based on samples and does not bound unsampled extrema. Sections and research comparison force the approved geometry. The browser tests exercised both directions of hysteresis, both projections, weathered sandstone shadows, and the Jaṅghā detail and Refined kūṭastambhas layer toggles. [Surface distances](../../geometry/verification/geometry-lod-followup/surface-distance.json) · [Browser checks](../../geometry/verification/geometry-lod-followup/runtime-checks.json)

At a 145 m orthographic span the tested frontal and oblique pairs have matching thresholded silhouettes in all four presets. Mean absolute RGB difference on the visible union ranges from 0.038 to 0.070 levels out of 255. The largest fraction of pixels changing by more than 12 in any channel is 0.171%. [All four presets, matched front and oblique](../figures/h3-lod-stone-presets.png) · [Image comparisons](../../geometry/verification/geometry-lod-followup/views.json)

## Memory during the handoff

| View and material | Approved before swap | Both buffer sets during first proxy draw | Proxy after release |
| --- | ---: | ---: | ---: |
| Clay, full distant view | 110.29 MiB | 130.81 MiB | 89.09 MiB |
| Shadowed weathered sandstone, full distant view | 147.29 MiB | 167.81 MiB | 126.09 MiB |

The measured orthographic zoom-in transition back to original peaks at 123.01 MiB in clay, with fewer buffers in view. Weathered sandstone adds about 37 MiB of tracked texture and shadow-target storage in the distant view. The figures count tracked WebGL buffers and estimated explicit texture and render-target allocations. Browser and driver overhead, default framebuffer storage, and CPU-side arrays are outside those GPU totals. [Transition records](../../geometry/verification/geometry-lod-followup/runtime-checks.json)

## Reproduce the study

Start from the approved H3 GLB and the archived experimental proxy generated by the initial trial. Install `rtree` with the repository's Python geometry dependencies for the nearest-triangle search.

```sh
node scripts/prepare-h3-lod-pack.mjs /path/to/v10.8d-h3.glb /path/to/h3-far-proxy.glb /path/to/output
python scripts/measure-h3-lod-surface.py /path/to/output
BIJAMANDAL_CHROMIUM=/path/to/chrome node scripts/benchmark-h3-lod-followup.mjs /path/to/v10.8d-h3.glb /path/to/h3-far-proxy.glb /path/to/output
python scripts/summarize-h3-lod-followup.py /path/to/output
```

The study was repeated on the frozen production successor. [v10.9e H3 follow-up](distance-dependent-geometry-lod-v10.9e.md)
