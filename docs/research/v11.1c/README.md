# v11.1c continuous moulding integration

The six corrected review derivatives pass exact-coordinate topology checks after export. The [topology correction and checksum record](topology-correction/) documents the repaired meshes. The original integration checks and plates below document fb5450f.

The v11.1b crop ends on plateaus. Its two accepted cuts do not establish the bearing footprints at the ends of the complete kumbha. The original kumbha station table has zero offset at both endpoints. At x = 10.175 m on the south face that puts both ends at radius 11.500000 m.

Sections through the full v11.0f H1 GLB, 10 µm inside each adjacent band, give the following results. All radii are in metres.

| Bearing elevation | Radius below | Radius above | Existing outer edge of contact |
| --- | ---: | ---: | ---: |
| 5.140000 m, khura / kumbha | 11.543648 | 11.565217 | 11.543648 |
| 8.469685 m, kumbha / kalaśa | 11.471014 | 11.530769 | 11.471014 |

Returning both lower-band endpoints to the original datum would move the contact edge inward by 43.65 mm at the lower bearing. At the upper bearing the contact edge would move outward by 28.99 mm. The changes affect the contact footprint even with course elevations held fixed.

Run `python geometry/check_v11_1c_bearings.py full-v11.0f-h1-masonry.glb` from the repository root to reproduce the sections. The source endpoint values are in `geometry/bijamandal_v10_0_access.py`.

## Integrated H1 checks

The architectural review accepted both footprint changes subject to complete interface verification. The H1 full and web candidates now include the eight connected profiled bands from jadyakumbha through kalaśa. The retained jagatī supplies the platform controls. The exporter checks all other placements against v11.0f after decoding.

[Full bearing polygons and measurements](bearings.json) cover nine interfaces from platform to wall. [Mesh and joint measurements](h1.json) cover the eight exported bands and four cardinal passages. [Section checks](sections.json) and [retained access contacts](contacts.json) record the other geometry checks at this checkpoint. The contact table includes inherited intersections with stairs and cheeks. It compares volumes for architectural review.

## Bearing and access results

The integrated contact at each reviewed bearing is 481.1218 m². At the khura / kumbha bearing this reduces the deployed contact by 5.5010 m². At the kumbha / kalaśa bearing it increases contact by 3.6223 m². The projected upper footprint outside the lower footprint is below 0.00001 m² at each reviewed interface. These are geometric measurements.

All eight revised bands passed checks for watertightness, winding, degenerate faces and self-intersections. The largest residual across 53,704 scheduled groove samples was 0.00218 mm. Each cardinal entrance retained a clear 2.600 m strip through 129 sampled levels. Of 300 band–access pairs tested for volumetric intersection, 28 overlapped in both versions. The largest absolute volume change was 0.282 litres at a karnaka / stair pair. The jadyakumbha overlap with each cheek increased from about 21.351 to 21.528 litres. The entrance and stair geometry was retained.

## Matched architectural plates

Each pair shows v11.0f on the left and v11.1c on the right. At the 1280 × 820 full-elevation scale the thresholded silhouette changed by zero pixels for each hypothesis. The detail views show the continuous projecting and recessed faces and the broader groove junction. [Silhouette counts](plates/silhouettes.json)

| Model | Elevation | Silhouette | Diffuse | Raking light | Head-to-bed detail |
| --- | --- | --- | --- | --- | --- |
| H1 | [Elevation](plates/h1-elevation-diffuse.webp) | [Mask](plates/h1-silhouette.png) | [Return](plates/h1-return-diffuse.webp) | [Return](plates/h1-return-rake.webp) | [Junction](plates/h1-junction-rake.webp) |
| H2 | [Elevation](plates/h2-elevation-diffuse.webp) | [Mask](plates/h2-silhouette.png) | [Return](plates/h2-return-diffuse.webp) | [Return](plates/h2-return-rake.webp) | [Junction](plates/h2-junction-rake.webp) |
| H3 | [Elevation](plates/h3-elevation-diffuse.webp) | [Mask](plates/h3-silhouette.png) | [Return](plates/h3-return-diffuse.webp) | [Return](plates/h3-return-rake.webp) | [Junction](plates/h3-junction-rake.webp) |

## Complete-model desktop measurements

Local Chrome on an Apple M3 Pro, with one fresh page per variant. Ready time covers local asset load through first rendered capture. GPU time is the median of ten timed elevation frames following warm-up. Buffers are WebGL buffer allocations. Each pair below gives v11.0f → v11.1c. Single-run load times include local cache effects.

| Model | Buffers (MiB) | Ready (ms) | GPU (ms/frame) | Measurements |
| --- | ---: | ---: | ---: | --- |
| H1 | 138.52 → 136.77 | 254.50 → 206.00 | 12.85 → 11.29 | [Raw frames](h1-browser.json) |
| H2 | 139.84 → 138.09 | 223.80 → 265.40 | 12.77 → 11.78 | [Raw frames](h2-browser.json) |
| H3 | 161.38 → 159.63 | 320.20 → 269.30 | 13.99 → 13.03 | [Raw frames](h3-browser.json) |

## Export verification

H1 passed geometry and access checks before propagation. Across all six decoded exports, the eight replacement meshes and their placement matrices match full H1. Within each format, all 226 base and entrance nodes checked match across H1, H2 and H3. Each export also verifies all other mesh placements against its own checksum-pinned v11.0f parent.

The full and web GLBs are in the local review directory `bijamandal-v11.1c-review`. The manifests here record their names, hashes, sizes and parent models. Run `node scripts/check-v11.1c-exports.mjs REVIEW_DIRECTORY h1 h2 h3` to repeat the cross-export comparison. These candidates await architectural review. v10.9e remains authoritative and v11.0f remains deployed.
