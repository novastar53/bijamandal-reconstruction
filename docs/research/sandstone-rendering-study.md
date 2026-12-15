# Sandstone close-up rendering study

The two-resolution v11.0d wall benchmark measured 78.8 ms at 1,280 × 820 and 22.1 ms at 640 × 410 for the same weathered-sandstone close-up. Submitted geometry and draw calls matched. The comparison points to pixel workload and motivates examining the stone shader separately. [Original two-resolution benchmark](v11.0d-complete-jangha.md#renders-and-gpu-investigation)

This follow-up uses the published v10.9e H1 checksum and the existing viewer lights, materials and cameras. The three shader programs submit the same geometry, draw calls and bounds. All measurements use direct WebGL GPU timer queries on Chrome 159, ANGLE Metal and Apple M3 Pro, at 1,280 × 820. Each fixed cell contains 32 queries over two shader orders. Shadows and ambient occlusion are off.

## Shader isolation

The reference blends three albedo samples and three packed normal and roughness samples in physical coordinates. The albedo diagnostic retains the colour projections and procedural variation while omitting the packed surface map. The axis trial skips texture samples whose normalized projection weight is below 3.5%, renormalizes the remaining blend and uses explicit texture gradients across the sample branches. It tests a shader option on the same asset.

| Camera and stone | Reference median GPU | Albedo diagnostic | Axis trial |
| --- | ---: | ---: | ---: |
| Weathered, whole temple | 18.13 ms | 14.17 ms | 18.28 ms |
| Weathered, south-east close-up | 73.69 ms | 50.81 ms | 64.97 ms |
| Weathered, cardinal shrine | 16.30 ms | 14.36 ms | 17.28 ms |
| Fresh, south-east close-up | 77.83 ms | 54.42 ms | 65.53 ms |
| Fresh, cardinal shrine | 16.48 ms | 14.37 ms | 18.63 ms |

The albedo diagnostic points to a substantial packed-surface cost in both close-ups and also removes part of their appearance. On the weathered close-up about 5,829 foreground pixels changed by more than eight levels in an RGB channel. The axis trial yielded an approximately 12% close-up speed-up for weathered stone and a small image deviation in the tested cameras. It slowed the cardinal fixtures where many carved surface directions mix. These measurements support keeping both diagnostics as comparisons. [Timings and image deviations](../../geometry/verification/sandstone-performance/sandstone-summary.json) · [Matched captures](../figures/sandstone-visual-comparison.webp)

## Resolution during orbit

A review controller steps down through 100%, 82%, 67% and 50% of normal drawing-buffer dimensions only during active orbit, using consecutive timing thresholds to suppress rapid changes. It returns to the full buffer for a settled view or when leaving orbit for analysis. The drawing has the same geometry at every scale. In the timed weathered orbit, the close-up median fell from 76.6 ms to 17.3 ms on reaching 50%. A separate fixed-camera test measured 37.7 ms at 67% and 16.6 ms at 50%. The image before and after the scripted interaction matched byte for byte at full resolution. The report measures local hardware and a timer-query-driven fixture. Physical mobile performance and a production fallback for devices without timer queries remain unverified. [GPU comparison and orbit plot](../figures/sandstone-gpu-study.webp)

The experiment lives in a separate research branch. Its diagnostic shaders and controller are opt-in in the review fixture. The published viewer keeps the approved material and resolution defaults. [Raw browser measurements](../../geometry/verification/sandstone-performance/sandstone-browser.json)

## Reproduction

~~~sh
node scripts/run-sandstone-study.mjs "$STUDY" "$V109E_WEB_H1"
python geometry/render_sandstone_performance.py "$STUDY"
~~~

Use the certified H1 optimized GLB and the installed Three.js and Playwright dependencies. Set `BIJAMANDAL_CHROMIUM` to the system Chrome executable to measure that build. The script checks the GLB checksum before running.
