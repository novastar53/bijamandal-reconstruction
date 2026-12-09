# Bijamaṇḍal stone material study

This branch adds four selectable surface treatments to the Three.js viewer. The opening view remains the original architectural clay. The v10.5d models and previous archives use their existing GLBs, dimensions, layers and section controls. The study keeps its rendering changes separate from the architecture and its production deployment. [Study issue #27](https://github.com/novastar53/bijamandal-reconstruction/issues/27)

| Preset | Appearance |
| --- | --- |
| Architectural clay | Original GLB shading and the existing uniform-colour option. |
| Black basalt | Fine-grained matte charcoal stone. This is an **alternative visualisation**. |
| Weathered dark sandstone | Muted brown and grey mineral variation and restrained patina, graded with reference to photographs of the remains. |
| Freshly carved sandstone | Warmer buff stone with quieter colour variation and a shallower surface normal effect. |

The National Monuments Authority photographs show dark grey-brown and reddish weathering on the remains and carved fragments. One NMMA entry identifies an individual Bijamaṇḍal architectural fragment as red sandstone. The grade interprets photographic appearance. The available sources leave the original finish and building-wide stone specification unresolved. [Site photographs](https://www.nma.gov.in/showfile.php?lang=1&level=2&lid=1875&ls_id=1533&nma_type=0#page=52) · [NMMA fragment record](https://nmma.nic.in/nmma/antiqDetail.do?refId=1388501&state=MP)

## Initial H1 renders

- [Full-temple comparison](figures/stone-study-full-temple.png)
- [Mahānāsī, gavākṣa jāla and kūṭastambha close-ups](figures/stone-study-carving-details.png)

Each subject uses the same geometry, camera, scale and background across all four presets. Clay retains its original architectural rig. The three stone presets share a filtered HDR daylight environment, broad directional light and bounce. They remain matte dielectrics and use no mesh displacement.

## Texture preparation and loading

The albedo and surface maps are seamless. Triplanar projection uses world coordinates in the reconstruction metre frame, including instance transforms. Locally imported GLBs use their existing scene units. The initial tile spans 1.22 m for basalt, 1.36 m for weathered sandstone and 0.93 m for fresh sandstone. A low-amplitude coordinate warp breaks up repeated features, and slower variations alter colour across adjacent architectural blocks. Normal perturbation stays shallow so the geometry still defines the carved relief.

The shader samples an sRGB albedo and a linear map containing normals and roughness. The sandstone variants share that linear map. The viewer caches the texture maps, lighting environment and smooth and flat material variants across repeated meshes and model switches. It loads these resources only when a stone is selected. Compatible hardware selects KTX2; WebP is available as a fallback and for comparison with `?stoneTextures=webp`.

The colour grades and packed maps use CC0 source scans. The HDR environment also comes from Poly Haven. Site photographs served as reference and are not bundled. [Rock 01](https://polyhaven.com/a/rock_01) · [Rock Surface](https://polyhaven.com/a/rock_surface) · [Kloofendal 48d Partly Cloudy Pure Sky](https://polyhaven.com/a/kloofendal_48d_partly_cloudy_puresky) · [Poly Haven licence](https://polyhaven.com/license)

To regenerate the maps, place each asset's 1K Diffuse, Normal (GL) and Rough PNGs in a source directory as `rock_01-albedo.png`, `rock_01-normal.png`, `rock_01-roughness.png` and the corresponding `rock_surface-*.png` files. Place the 1K HDR environment there as `daylight.hdr`.

```sh
.venv/bin/python scripts/prepare-stone-textures.py /path/to/sources --basisu /path/to/basisu
npm run dev
```

The release geometry is used as generated. With `viewer/generated/v10.5d-h3.glb` present, run `node scripts/review-stone-materials.mjs` to render and measure, then `.venv/bin/python scripts/assemble-stone-plates.py` to compose the PNGs.

## Initial H1 rendering benchmark

The local benchmark used v10.5d H1 in Chrome 158 on an Apple M3 Pro with ANGLE Metal and a 940 × 732 CSS-pixel viewport. It measured 27 orbit redraws per preset and view after warm-up. GPU pass times use the browser's WebGL timer query and omit unavailable or disjoint results. Redraw intervals include browser refresh pacing. The full view used 674 draw calls and 17,128,672 submitted triangles for every preset. The mahānāsī close-up used 151 calls and 11,012,918 triangles. [Raw browser measurements](stone-material-benchmark.json)

| Preset | Full-temple GPU pass, median | Mahānāsī GPU pass, median | Full-temple redraw interval, median |
| --- | ---: | ---: | ---: |
| Architectural clay | 10.59 ms | 5.22 ms | 16.6 ms |
| Black basalt | 15.24 ms | 7.37 ms | 16.7 ms |
| Weathered dark sandstone | 16.66 ms | 7.53 ms | 16.6 ms |
| Freshly carved sandstone | 22.01 ms | 7.39 ms | 16.5 ms |

With KTX2, an active albedo and packed surface pair occupied 1.05 MB of GPU texture data including mipmaps. The equivalent WebP textures would occupy about 6.99 MB after RGBA8 upload. These figures cover the active pair and exclude the lighting environment, retained presets and renderer overhead. The map-pair transfer sizes were 0.51–0.54 MB for KTX2 and 0.98–1.00 MB for WebP. A cold first stone selection also fetches the 1.44 MB environment and, on the KTX2 route, about 0.59 MB of transcoder files before HTTP compression. On the local test server the first basalt selection took 204 ms with KTX2 and 126 ms with WebP. A matched weathered sandstone mahānāsī render differed by 0.84% RGB root mean square between the two delivery formats. These timings describe one desktop browser and GPU.

## Initial viewer checks

The asset-free build and the local build with all 14 catalogue entries passed. Browser checks exercised preset changes, the basalt label, archive selection with the active preset retained, the section plane, and the Mahānāsī and Gavākṣa jāla layer controls. Switching surface presets reused the current GLB without redownloading it. SHA-256 checks also matched the 11 previously published web archives and the three archived v10.4c detail models.

## Second visual refinement

### Material and close-range scale

The basalt grade is darker and closer to neutral, with stronger fine mineral grain, reduced broad mottling and a matte roughness range of 0.76–0.91. It remains an alternative visualisation. Weathered dark sandstone retains the accepted colour, variation, normal strength and 1.36 m tile. Fresh sandstone uses a slightly tighter tile, a shallow increase in fine surface relief, and lower sky and bounce contribution so that direct light reveals the carved edges. The original clay retains its original lighting and is the opening view.

The close-range scale trial compared tile lengths of 0.55×, 1× and 1.70× under identical diffuse light at the same cardinal jāla. The selected tile lengths are 0.91 m for basalt, 1.36 m for weathered sandstone and 0.80 m for fresh sandstone. Tile length measures the map footprint, which contains many grain features. Hardy's photographs of surviving Bijamaṇḍal carving show granular or pitted faces at a much smaller scale than the raised scrolls, with broad differences between sunlit planes and recesses. The larger visual breaks in those photographs also include edge loss and weathering. The coarse trial brought broad mottling too close to the scale of the ornament, while the fine trial made long runs read more uniformly. The selected grades keep band edges and recessed fields legible and leave structural and weathering damage out of the surface maps. The prints provide a visual reference for relative scale, texture and lighting. The tiles, roughness and normal strength remain study parameters. [Hardy, Figures 34 and 48](https://orca.cardiff.ac.uk/id/eprint/2155/) · [NMA site photographs, Annexure V](https://www.nma.gov.in/showfile.php?lang=2&level=2&lid=1875&ls_id=1533&nma_type=0#page=52)

### Daylight and quality controls

Diffuse daylight starts at azimuth −38° and elevation 43°. Oblique sunlight starts at 24° and 22°. Both use the filtered HDR sky and a directional key with adjustable azimuth and elevation. Bearings are relative to the model, with 0° along +Z and 90° along +X. Standard mode uses the sky and directional light. High quality adds filtered directional shadows and depth-based screen-space ambient occlusion, both independently switchable. The shadow map is cached while orbiting and refreshed when geometry visibility, clipping or sunlight changes. Ambient occlusion samples nearby visible surfaces using the camera's depth pass, so it is most useful at close-range junctions. The effect is unavailable on hardware without the required floating-point render-target extension. The archived GLBs and the layer and section controls did not change.

### Matched H3 renders

- [Full temple under both daylight settings](figures/stone-refinement-temple.webp)
- [Diffuse daylight details](figures/stone-refinement-diffuse.webp)
- [Oblique sunlight details](figures/stone-refinement-oblique.webp)
- [Cardinal jāla texture-scale trials](figures/stone-refinement-scale.webp)
- [Shadows and occlusion isolated in fresh sandstone](figures/stone-refinement-effects.webp)

The material plates compare diffuse daylight in Standard mode with oblique daylight in High quality. The isolated effects plate holds the oblique sunlight fixed and enables shadows and occlusion separately. Clay is identical across the lighting settings.

### Repeated H3 GPU trials

Chrome 158 on an Apple M3 Pro measured the full H3 temple and a mahānāsī close-up under oblique daylight. Cases ran in three independently shuffled rounds using a recorded seed. Each case warmed up for three draws and collected nine measurements per round, omitting GPU timer queries that were unavailable or disjoint. The desktop framebuffer was 940 × 732. The phone-shaped test used the same Mac GPU in a Pixel 7 browser profile with a 412 × 839 CSS viewport and a 618 × 1258 framebuffer. Physical mobile hardware was unavailable. [Per-trial measurements and texture timings](stone-refinement-benchmark.json)

| Preset or effect | Full H3, median GPU pass | Mahānāsī, median GPU pass | Phone viewport on Mac GPU, full H3 |
| --- | ---: | ---: | ---: |
| Architectural clay | 11.83 ms | 5.25 ms | 14.45 ms |
| Black basalt, Standard | 15.30 ms | 7.70 ms | 29.69 ms |
| Weathered sandstone, Standard | 15.84 ms | 7.55 ms | 30.99 ms |
| Fresh sandstone, Standard | 14.93 ms | 7.65 ms | 29.75 ms |
| Fresh sandstone, shadows only | 20.35 ms | 9.05 ms | 45.92 ms |
| Fresh sandstone, occlusion only | 15.34 ms | 8.44 ms | 31.42 ms |
| Fresh sandstone, High quality | 17.51 ms | 9.97 ms | 40.15 ms |

Relative to Standard fresh sandstone, the isolated median overheads were 5.42 ms for cached shadows and 0.41 ms for occlusion in the desktop full view, and 1.40 ms and 0.79 ms in the close-up. Measure the combined mode directly because medians from separate runs vary with background GPU work and clock state. Dragging the sun direction took 27.08 ms for a full model pass with shadows versus 15.01 ms in Standard. That update submitted 1,384 draws and 43.87 million triangles, including the shadow pass. Steady Standard views used 692 draws and 21.93 million triangles. The desktop orbit redraw interval was 16.4–17.1 ms across the tested conditions and reflects browser frame scheduling.

The active texture pair still occupies 1.05 MB on the tested KTX2 route. The WebP upload remains about 6.99 MB in RGBA8. The first local basalt selection took 184 ms with KTX2 and 105 ms with WebP, including the daylight texture. A matched sandstone close-up differed by 0.56% RGB RMS across texture formats.

Both build profiles passed. Six model-inclusive browser tests and two asset-free browser tests passed, including archive selection, stable dimensions, independent ornament layers, sectioning under High quality, daylight controls, and opening a local GLB without uploading it. The existing 14 archive checksums matched. The deployed catalogue and publication workflow remain on the released baseline.

### Release checks

Architectural clay is the opening material, and Standard is the default stone rendering quality. While a pointer drags either sunlight slider, the viewer previews the new direction with direct light and suspends shadow-map regeneration. It restores the selected shadows on release or cancellation, with a single refreshed map. Keyboard adjustments update the shadows with the angle. The AO render target uses a sample count supported by both the colour and depth buffers. Devices without floating-point targets use the directional and hemisphere lights for both daylight profiles. They skip loading the HDR environment and retain the material and directional-shadow controls.

Browser checks cover delayed and rapid preset changes, repeated model changes, cache reuse for the shared normal and roughness map and HDR environment, failed map requests, retry, and WebP fallback. Orthographic and perspective AO were exercised with zoom, clipping and layer changes. All fourteen production model IDs, their dimensions, the existing archaeological provenance and the publication approval gate were preserved. Physical mobile hardware was unavailable and mobile performance remains unverified.

The distributed Rock 01 and Rock Surface derivatives and the Kloofendal 48d Partly Cloudy (Pure Sky) HDR environment use Poly Haven's CC0 1.0 dedication. The HDR credits are Greg Zaal (original) and Jarod Guest (sky edit). The archaeological photographs served as visual references. [Poly Haven CC0 documentation](https://polyhaven.com/license) · [HDR credits](https://polyhaven.com/a/kloofendal_48d_partly_cloudy_puresky)

The Pages reuse option verifies the SHA-256 manifest of the fourteen v10.5d production GLBs against the previous approved Pages artifact before building the viewer. It uses the same `PAGES_MODEL_PUBLIC_APPROVED` gate as the generation path. This preserves each public file byte for byte across the viewer-only release. [Production model checksums](v10.5d-production-models.sha256)

### Production verification

The production viewer was verified against the archive-based Pages deployment at `9a44761`. All fourteen public GLBs matched their pre-release SHA-256 checksums. The regenerated intermediate build produced different file bytes, so the production deployment reused the previous approved archive. The original model catalogue, architecture and publication approval variable are unchanged. [Successful Pages run](https://github.com/novastar53/bijamandal-reconstruction/actions/runs/48344569456) · [Production viewer](https://blog.vikrampawar.com/bijamandal-reconstruction/)

Production Chrome loaded both KTX2 maps and the HDR environment on supported hardware. The live browser checks passed for all fourteen selections and their heights, ornament toggles, section clipping, cache reuse, failed map recovery and WebP fallback, both AO projections, and suspended shadow regeneration while dragging. The first live cache test exceeded its 20-second wait for a 31 MB model download. It passed on retry using the existing production test's 60-second download allowance. The asset-free local model test passed separately.
