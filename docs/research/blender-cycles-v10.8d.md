# Blender Cycles · approved v10.8d H1 experiment

Blender Cycles is the offline high-fidelity renderer for Bijamaṇḍal. The architectural source remains the parametric Python generators, and the public interactive viewer remains Three.js. The comparison uses a copy of the approved full-detail H1 export as a read-only input. The experiment adds cameras, stone shaders and lighting in Blender. [Research issue #58](https://github.com/novastar53/bijamandal-reconstruction/issues/58) · [v12.0 presentation plan](v12.0-presentation-plan.md)

## Geometry and cameras

Blender imports the 171,995,428-byte full-detail GLB identified by the v10.8d review ledger. A temporary GLB copy adds source IDs to node metadata and copies the binary chunk verbatim. The audit compares every imported local vertex and oriented triangle with the approved GLB. It also checks every placement's world matrix, source name and mesh identity. Blender keeps **1,162 placements**, **207 shared templates**, **8,902,876 unique oriented triangles**, and **27,568,720 placed triangles**. The full extent is approximately **56.40 × 56.40 × 82.49 m** in Blender's metre frame, including stairs. The maximum world-matrix element difference is **1.91 × 10⁻⁶**. No GLB source vertices are dropped. The source hash is verified before and after the import. [Approved architecture and export evidence](v10.8d-integrated-roofs-and-crown.md) · [Detailed import audit](../../geometry/verification/blender-v10.8d/import-audit.json)

GLB coordinates `(x, y, z)` become Blender coordinates `(x, −z, y)`. Both renderers use the same full-resolution input, camera position, aim, near and far planes, projection and framing. The east elevation and three details use an orthographic camera. The southeast perspective puts the eye at 1.65 m above the model origin. The comparison checks seven projected landmarks per camera and preset. The largest discrepancy is 0.0025 pixels at the 980 × 820 capture size. The geometry includes the approved carved surfaces. The study adds no speculative figures, masonry seams, displacement or terrain. [Camera and lighting settings](../../scripts/blender/comparison.json) · [Camera audit](../../geometry/verification/blender-v10.8d/camera-checks.json)

## Material and daylight

| Preset | Cycles treatment |
| --- | --- |
| Architectural clay | Approved H1 vertex colours with a matte Principled BSDF. The released browser stage uses its original clay rig and No Tone Mapping. Cycles uses the HDR and sun rig and AgX. |
| Weathered dark sandstone | Released weathered grade at a 1.36 m tile length. Colour and patina are informed by photographs of the site. |
| Freshly carved sandstone | Released buff grade at a 0.80 m tile length, with the lower sky multiplier and its own normal and roughness settings. |
| Black basalt | Released dark neutral grade at a 0.91 m tile length. Labelled an **alternative visualisation**. |

The stone representations share the published WebP albedo and normal/roughness data, so both test renderers use the same texture delivery in this comparison. Cycles reconstructs the world-coordinate triplanar blend, modulation, normal perturbation and roughness range in a node graph. The normal maps perturb the shader only. The Three.js production catalogue and texture-delivery configuration remain separate from the experiment. [Material grades, licences and comparanda](../stone-material-study.md)

The Cycles rig uses a Poly Haven Kloofendal 48d Partly Cloudy Pure Sky HDR environment and a directional sun. The stone comparisons use azimuth 57° and altitude 33° in both renderers. Cycles uses a 0.75° sun, diffuse and glossy interreflection and AgX at +0.45 exposure. Three.js uses the released ACES filmic transform for stone and directional shadow maps. These renderers produce different shadow edges, bounce light and display response even with identical geometry and framing. The matched cameras and geometry support an architectural comparison. Because the lighting rigs, tone maps and exposure differ, the plates do not isolate renderer quality. The Cycles light and display choices belong to the presentation. The normal and colour maps are prepared from Poly Haven's Rock 01 and Rock Surface and, together with the sky, are CC0. Reference photographs informed the weathered grade. [Rock 01](https://polyhaven.com/a/rock_01) · [Rock Surface](https://polyhaven.com/a/rock_surface) · [HDR source and credits](https://polyhaven.com/a/kloofendal_48d_partly_cloudy_puresky) · [CC0 terms](https://polyhaven.com/license)

## Matched review images

- [Complete east elevation](../figures/cycles-v10.8d-elevation.webp)
- [Ground-level southeast oblique](../figures/cycles-v10.8d-ground-oblique.webp)
- [Mahānāsī close-up](../figures/cycles-v10.8d-mahanasi.webp)
- [Bhūmi 3 principal kūṭastambha close-up](../figures/cycles-v10.8d-kutastambha.webp)
- [Jaṅghā and pilaster detail](../figures/cycles-v10.8d-jangha.webp)

## Apple M3 Pro timing and memory

Blender 5.2.4 LTS ran on macOS 26.2 on the 12-core CPU and 18-core Metal GPU with 18 GiB of unified memory. The 20-frame gallery uses the CPU with persistent scene data. The separate benchmark renders the weathered east elevation and mahānāsī in two paired trials with reversed CPU/Metal order and warm Metal shader caches. Each trial starts a fresh Blender process. Cycles rebuilds its scene data for each capture. Both devices use the same 980 × 820 images, 32 maximum samples, adaptive threshold 0.025, 12 minimum samples, six maximum bounces and CPU OpenImageDenoise. Metal uses the GPU with MetalRT enabled and leaves CPU rendering disabled.

| Measure | CPU | Metal with MetalRT |
| --- | ---: | ---: |
| East elevation median render | 3.91 s | 3.25 s |
| Mahānāsī median render | 8.92 s | 3.37 s |
| Highest process resident set | 4.15 GiB | 3.52 GiB |
| Highest macOS process memory footprint | 3.97 GiB | 7.95 GiB |

The first Metal pilot took 267.32 s inside the render call after a cold shader start. macOS's Metal compiler processes were active during initial setup. The pilot used the same GLB, shot and samples with an earlier HDR and exposure setting. The paired trials exclude that cold event. The memory figures are macOS process high-water marks across the two shots, including scene load and denoising. Neither metric isolates dedicated GPU memory, and the resident set can differ from the footprint that macOS charges to the process. These results describe one Mac and one scene. [Run-by-run measurements](../../geometry/verification/blender-v10.8d/benchmark.json) · [Hardware, cold pilot and exact texture bytes](../../geometry/verification/blender-v10.8d/environment.json)

## Source archive and local project

The full-detail `full-v10.8d-h1.glb` is preserved in the owner's immutable private GitHub Release `v10.8d-full-h1`. The release includes a source manifest and SHA-256 file. An independent download matched all **171,995,428 bytes** and SHA-256 `c053af335f85163ac7ad9a5fccc9b63e49899acdade517cc33424adb56e22871`. Re-importing the freshly downloaded file reproduced every recorded geometry result, including all 1,162 component identities and transforms. The archived source is tied to architectural commit `7fa6e15b5848f94dfb243b93e890696ba9e1659e`. [Archive verification](../../geometry/verification/blender-v10.8d/source-archive.json) · [Reviewed full-detail export ledger](../../geometry/verification/v10.8d/export-full-h1.json)

The offline archive package contains the original packed project, restored GLB, input manifest, asset checksums and regeneration recipe. The manifest records the private archive repository and release needed for an authenticated restore. Use a fresh destination and pass the downloaded file through the approved ledger check before running Blender.

```sh
gh release download v10.8d-full-h1 --repo OWNER/PRIVATE_ARCHIVE --dir /path/to/restore
(cd /path/to/restore && shasum -a 256 -c SHA256SUMS)
```

## Reproduction

Use the repository root and the checksum-verified, restored full-detail v10.8d H1 asset. Install the JS dependencies with `npm ci`. The Three.js reference uses Chrome through Playwright. Blender provides its glTF importer, NumPy and OpenImageDenoise. The comparison plate uses Python with NumPy, Pillow, WebP support and a Latin Extended TrueType font. Set BIJAMANDAL_PLATE_FONT if Arial or DejaVu Sans is unavailable. The tested environment uses Three.js 0.187.0, Playwright 1.65.2, Vite 8.4.1 and Chrome 158.0.8127.108. Blender bundles NumPy 2.3.4. The plate generator ran with Python 3.13.1, NumPy 2.3.5 and Pillow 12.3.0. Blender 5.2.4 LTS, Darwin arm64, build `cd5dc428cce1`, is the tested executable. [Blender LTS](https://www.blender.org/releases/5-2/) · [GPU rendering manual](https://projects.blender.org/blender/blender-manual/src/branch/main/manual/render/cycles/gpu_rendering.rst?display=rendered)

```sh
blender -b --factory-startup --python-exit-code 1 --python scripts/blender/prepare_scene.py -- /path/to/full-v10.8d-h1.glb /path/to/study
BIJAMANDAL_CHROMIUM=/path/to/chrome node scripts/blender/render-three.mjs /path/to/full-v10.8d-h1.glb /path/to/study
blender -b --factory-startup --python-exit-code 1 --python scripts/blender/render_cycles.py -- /path/to/study/approved-v10.8d-h1.blend /path/to/study/cycles --device cpu --save-project --reuse-render-data
python scripts/blender/assemble_comparison.py /path/to/study
python scripts/blender/benchmark_metal.py /path/to/Blender /path/to/study/approved-v10.8d-h1.blend /path/to/study/benchmark
```

The saved Blender project opens on the east elevation with the original clay grade. Its shared stone materials, HDR and five cameras are in the local project. Reopening the saved file verified all four presets, the five cameras, the full component roster and the exact bytes of six packed texture and lighting assets. [Packed project audit](../../geometry/verification/blender-v10.8d/packed-project.json) Individual figures in the plates are 980 × 820 source pixels before compositing into the review layout. The scene, screenshots and logs are generated output. Git records the recipe, numerical checks and review plates.
