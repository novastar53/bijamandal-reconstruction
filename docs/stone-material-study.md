# Bijamaṇḍal stone material study

This branch adds four selectable surface treatments to the Three.js viewer. The opening view remains the original architectural clay. The v10.5d models and previous archives use their existing GLBs, dimensions, layers and section controls. The study keeps its rendering changes separate from the architecture and its production deployment. [Study issue #27](https://github.com/novastar53/bijamandal-reconstruction/issues/27)

| Preset | Appearance |
| --- | --- |
| Architectural clay | Original GLB shading and the existing uniform-colour option. |
| Black basalt | Fine-grained matte charcoal stone. This is an **alternative visualisation**. |
| Weathered dark sandstone | Muted brown and grey mineral variation and restrained patina, graded with reference to photographs of the remains. |
| Freshly carved sandstone | Warmer buff stone with quieter colour variation and a shallower surface normal effect. |

The National Monuments Authority photographs show dark grey-brown and reddish weathering on the remains and carved fragments. One NMMA entry identifies an individual Bijamaṇḍal architectural fragment as red sandstone. The grade interprets photographic appearance. The available sources leave the original finish and building-wide stone specification unresolved. [Site photographs](https://www.nma.gov.in/showfile.php?lang=1&level=2&lid=1875&ls_id=1533&nma_type=0#page=52) · [NMMA fragment record](https://nmma.nic.in/nmma/antiqDetail.do?refId=1388501&state=MP)

## Matched renders

- [Full-temple comparison](figures/stone-study-full-temple.png)
- [Mahānāsī, gavākṣa jāla and kūṭastambha close-ups](figures/stone-study-carving-details.png)

Each subject uses the same geometry, camera, scale and background across all four presets. Clay retains its original architectural rig. The three stone presets share a filtered HDR daylight environment, broad directional light and bounce. They remain matte dielectrics and use no mesh displacement.

## Texture preparation and loading

The albedo and surface maps are seamless. Triplanar projection uses world coordinates in the reconstruction metre frame, including instance transforms. Locally imported GLBs use their existing scene units. The nominal tile spans 1.22 m for basalt, 1.36 m for weathered sandstone and 0.93 m for fresh sandstone. A low-amplitude coordinate warp breaks up repeated features, and slower variations alter colour across adjacent architectural blocks. Normal perturbation stays shallow so the geometry still defines the carved relief.

The shader samples an sRGB albedo and a linear map containing normals and roughness. The sandstone variants share that linear map. The viewer caches the texture maps, lighting environment and smooth and flat material variants across repeated meshes and model switches. It loads these resources only when a stone is selected. Compatible hardware selects KTX2; WebP is available as a fallback and for comparison with `?stoneTextures=webp`.

The colour grades and packed maps use CC0 source scans. The HDR environment also comes from Poly Haven. Site photographs served as reference and are not bundled. [Rock 01](https://polyhaven.com/a/rock_01) · [Rock Surface](https://polyhaven.com/a/rock_surface) · [Kloofendal 48d Partly Cloudy Pure Sky](https://polyhaven.com/a/kloofendal_48d_partly_cloudy_puresky) · [Poly Haven licence](https://polyhaven.com/license)

To regenerate the maps, place each asset's 1K Diffuse, Normal (GL) and Rough PNGs in a source directory as `rock_01-albedo.png`, `rock_01-normal.png`, `rock_01-roughness.png` and the corresponding `rock_surface-*.png` files. Place the 1K HDR environment there as `daylight.hdr`.

```sh
.venv/bin/python scripts/prepare-stone-textures.py /path/to/sources --basisu /path/to/basisu
npm run dev
```

The release geometry is used as generated. With `viewer/generated/v10.5d-h1.glb` present, run `node scripts/review-stone-materials.mjs` to render and measure, then `.venv/bin/python scripts/assemble-stone-plates.py` to compose the PNGs.

## Rendering benchmark

The local benchmark used v10.5d H1 in Chrome 158 on an Apple M3 Pro with ANGLE Metal and a 940 × 732 CSS-pixel viewport. It measured 27 orbit redraws per preset and view after warm-up. GPU pass times use the browser's WebGL timer query and omit unavailable or disjoint results. Redraw intervals include browser refresh pacing. The full view used 674 draw calls and 17,128,672 submitted triangles for every preset. The mahānāsī close-up used 151 calls and 11,012,918 triangles. [Raw browser measurements](stone-material-benchmark.json)

| Preset | Full-temple GPU pass, median | Mahānāsī GPU pass, median | Full-temple redraw interval, median |
| --- | ---: | ---: | ---: |
| Architectural clay | 10.59 ms | 5.22 ms | 16.6 ms |
| Black basalt | 15.24 ms | 7.37 ms | 16.7 ms |
| Weathered dark sandstone | 16.66 ms | 7.53 ms | 16.6 ms |
| Freshly carved sandstone | 22.01 ms | 7.39 ms | 16.5 ms |

With KTX2, an active albedo and packed surface pair occupied 1.05 MB of GPU texture data including mipmaps. The equivalent WebP textures would occupy about 6.99 MB after RGBA8 upload. These figures cover the active pair and exclude the lighting environment, retained presets and renderer overhead. The map-pair transfer sizes were 0.51–0.54 MB for KTX2 and 0.98–1.00 MB for WebP. A cold first stone selection also fetches the 1.44 MB environment and, on the KTX2 route, about 0.59 MB of transcoder files before HTTP compression. On the local test server the first basalt selection took 204 ms with KTX2 and 126 ms with WebP. A matched weathered sandstone mahānāsī render differed by 0.84% RGB root mean square between the two delivery formats. These timings describe one desktop browser and GPU.

## Viewer checks

The asset-free build and the local build with all 14 catalogue entries passed. Browser checks exercised preset changes, the basalt label, archive selection with the active preset retained, the section plane, and the Mahānāsī and Gavākṣa jāla layer controls. Switching surface presets reused the current GLB without redownloading it. SHA-256 checks also matched the 11 previously published web archives and the three archived v10.4c detail models.
