# H3 distance-dependent geometry LOD investigation

The first experiment for [issue #29](https://github.com/novastar53/bijamandal-reconstruction/issues/29) compares a separately generated H3 proxy with the approved v10.8d H3 GLB. The approved original is checked before and after. The proxy simplifies only repeated upper kūṭastambhas and jaṅghā details. A candidate mesh is kept in the experiment only if it reduces triangles and its local bounds match within 0.00001 m. The full H3 scene bounds and architecture layer list match on reload. The whole tower, cardinal panels, roof seats, wall shell and crown use their original meshes.

The longer hardware-timed [shared mesh follow-up](distance-dependent-geometry-lod-followup.md) supersedes the initial mean orbit comparison. It records the 68.6 ms outlier, the unchanged frame interval, and the GPU timing, error and memory distributions.

## Measurements

Local Chrome on Apple M3 Pro at 1280 × 900, DPR 1, used the viewer's Three.js stage and clay lighting. The two runs per variant used fresh browser contexts and reversed order in the second run. Loading includes local HTTP transfer, parsing and the first submitted frame. Orbit timing includes animation-frame scheduling and a graphics finish. Buffer counts track `bufferData` allocations and exclude textures and driver allocations.

| Measure | Approved H3 | Experimental proxy |
| --- | ---: | ---: |
| GLB bytes | 42,604,196 | 27,913,896 |
| Submitted triangles | 26,488,366 | 18,228,838 |
| Draw calls | 246 | 248 |
| Tracked WebGL buffers | 110.3 MiB | 89.1 MiB |
| Local first model frame, observed range | 450–857 ms | 229–241 ms |
| Mean orbit redraw | 19.1 ms | 16.6 ms |

The trial reduces submitted triangles by about 31% and tracked buffer allocation by about 21.2 MiB. It adds two draw calls. The draw-call result should be investigated separately from triangle simplification before any change to the production viewer.

| Matched orthographic view | Silhouette intersection over union | Mean absolute RGB error on visible union | Pixels with at least one channel changing by more than 12 |
| --- | ---: | ---: | ---: |
| 145 m vertical viewing span | 1.000 | 0.038 / 255 | 0.093% |
| 25 m vertical viewing span | 1.000 | 0.045 / 255 | 0.067% |

The silhouette mask classifies pixels below RGB 248 in any channel. The comparison uses two fixed frontal views and clay. It does not establish an acceptable threshold across every stone preset, oblique silhouette, cut plane or mobile device. The study intentionally keeps the two loads independent, so its memory figures do not measure a live handoff with both streams resident. A projected-size handoff needs its own hysteresis, silhouette and section validation. Sections and close analysis should use the approved geometry throughout that evaluation.

[Matched H3 views](../figures/h3-lod-comparison.png) · [Geometry, browser and image-error measurements](../../geometry/verification/geometry-lod/)

## Local reproduction

```sh
node scripts/study-h3-geometry-lod.mjs /path/to/v10.8d-h3.glb /path/to/output
node scripts/benchmark-h3-lod.mjs /path/to/v10.8d-h3.glb /path/to/output/h3-far-proxy.glb /path/to/output
python scripts/compare-h3-lod.py /path/to/output
```

The local comparison uses a small study page and the existing renderer. The candidate has no production catalogue or Pages entry.
