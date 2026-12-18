# H1 vedībandha · v11.1b architectural review

**Architectural decision.** The continuous source profile, local bearing cuts, silhouette and broader head-to-bed junction are accepted. The junction is a modelling convention. v10.9e remains authoritative and v11.0f remains deployed.

[Review package and reproduction](#reproduction) · [Visual matrix](#visual-evidence) · [Rendering cost](#rendering-cost)

![South head and bed in raking daylight, across three materials](plates/head-raking.webp)

## What defines the profile

The source files match the v10.9e architecture commit [8a29d77](https://github.com/novastar53/bijamandal-reconstruction/tree/8a29d77ecc6922e099fc75912c30c46a9524a4e5/geometry). Their individual SHA-256 values are pinned in the input ledger. The [full H1 ledger](../../../geometry/verification/v10.9e/export-full-h1.json) identifies the receiving architecture.

| Source | Interpretation in this study |
| --- | --- |
| [Access generator](../../../geometry/bijamandal_v10_0_access.py#L53-L63) | The kumbha and kalaśa have their own station tables. The approved function interpolates linearly, then samples the midpoint of each slab. The study evaluates the function at its stations and removes the midpoint approximation. |
| [Earlier base generator](../../../geometry/bijamandal_v9_2_base.py#L17-L25) | The traced lower bands use shape-preserving cubic interpolation. Preserve that curvature where specified. Transplanting it to the kumbha would introduce an additional design choice. |
| [Articulated plan](../../../geometry/bijamandal_v9_plan.json) | The projecting corner is at (11.5, −11.5) m. The adjacent re-entrant vertex is at (11.5, −9.464439) m. Both adjacent planes follow the same offset through their common miter. |
| [Course schedule](../../../geometry/verification/v11.0b/quadrant-layout.json) and [loft](../../../geometry/study_v11_0b_masonry.py#L192-L217) | Preserve the actual bed and head positions, width, depth and returns. Interior slab boundaries have no independent architectural status. |

The base datum is 5.14 m and the kumbha height is 3.32968421 m. The review interval is 5.36–7.43 m. It includes source stations at 5.472968, 5.939124, 6.538467, 6.938029 and 7.370888 m. The minimum offset is −260 mm and the upper plateau is +280 mm. Preserve the slope breaks, plateaus, returned edges and geometric groove flanks. There is no discontinuous horizontal shelf inside this portion of the source profile. The separate platform controls retain the real up-facing and down-facing transitions and their original normals.

The v11.1a tangent blend was a proposal. Its largest plain-face difference from the exact source was 1.00055 mm in the independent section convention. v11.1b removes that blend. The result is a continuous surface with the admitted changes of slope. The maximum plain-face tessellation error after GLB encoding is **0.000382 mm** against a provisional 1 mm ceiling. The affine check includes vertices and crossings of source knots on the plain panels. The intentionally cut grooves are excluded.

![Profile, section datums and enlarged discrepancy](plates/profile.png)

## Locating the 67.9 mm reading

The independent measurement reproduces at **x = 10.175 m, elevation 7.021996942 m**, on the south-facing expanding upper flank. The same result occurs on the orthogonal face. The point is about 1.4 µm above the stored slab boundary at 7.021995544 m. The nominal slope continues across this boundary between the 54% and 67% stations. No architectural ledge occurs here.

The stepped face is 11.524481773 m from the axis. The source function gives 11.457593377 m. The v11.1a export gives 11.456593067 m. Of the **67.889 mm inward** displacement, 66.888 mm comes from removing the constant midpoint radius and about 1.000 mm from the proposed blend. The latter is removed in v11.1b. There is no new change of architectural datum.

Each row below uses 30,001 equal-height observations along one plain section including beds. Positive is outward. Percentiles are of the absolute distance in mm. The readback includes both faces and signed percentiles.

| Against stepped | Most inward | Most outward | RMS | P50 | P90 | P95 | P99 | Max absolute |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| v11.1a | −67.889 | +67.883 | 21.602 | 6.345 | 40.073 | 51.120 | 62.597 | 67.889 |
| v11.1b | −66.889 | +66.883 | 21.469 | 6.342 | 39.824 | 50.766 | 62.107 | 66.889 |

Probing immediately on both sides of the exported steps gives refined extremes of −66.890 and +66.889 mm near elevation 7.166764 m. The precise extremum depends on how the discontinuity is sampled.

The 3D comparison uses 6,000 area-weighted samples per direction, seed 73, exact nearest triangles and exposed reference positions from the bounded skin. The stepped-to-refined RMS, P95 and sampled maximum are 19.212, 41.555 and 49.081 mm. Reverse values are 12.896, 28.546 and 34.723 mm. These distances allow the closest point to change elevation. They answer a different question from the signed sections. The sampled maximum from refined back to v11.1a is 1.169 mm including the changed grooves.

## Why the junction lost depth

The south head at **x = 10.75783714 m** starts on the 5.4695686 m bed. At +1.5 mm the exported recess relative to that bed is 2.000 mm in the stepped control, 0.213 mm in v11.1a and 1.9995 mm in v11.1b.

The old loft takes the maximum of bed relief and a head that already fades toward the bed. At the head centre the bed falls as 1 − t and the head rises as t, where t is distance from the bed divided by 3 mm, clamped to [0, 1]. Subtracting the adjacent bed leaves 4 × max(0, 2t − 1) mm at sampled rows. The first half of the fade can disappear.

The stepped mesh sampled only 0 and 3 mm. Interpolating between those vertices happens to give 2 mm at half distance. The v11.1a mesh inserts rows at +1.39965 and +1.89317 mm. Interpolating the same rule through those rows predicts 0.21319 mm. This accounts for the measurement. The diagonal also affects the **side-to-side** profile, visible in the plot. The old centre value alone would conceal that asymmetry.

At the sampled vertices the generator takes the larger of bed depth B and head depth H. Its diagonal then connects the deepest corners. Across a junction flank the resulting triangles give a total recess of min(4 mm, B + H), measured from the plain profile. Relative to the adjacent bed the additional depth is min(4 mm − B, H). At 1.5 mm above the bed, the total depths at lateral distances of 0, 1.5, 2.25 and 3 mm are approximately 4, 4, 3 and 2 mm. The two combination rules agree on the centreline, so a transverse section is needed to distinguish them.

![Row sensitivity and full cross-head comparison](plates/junction.png)

| Above bed (mm) | Stepped | v11.1a | v11.1b |
| ---: | ---: | ---: | ---: |
| 0 | 0 | 0 | 0 |
| 0.75 | 1.000 | 0.000 | 0.999 |
| 1.50 | 1.9998 | 0.2131 | 1.9995 |
| 2.25 | 3.000 | 2.000 | 2.999 |
| 3.00 | 3.999 | 3.999 | 3.999 |
| 4.00 | 3.999 | 3.999 | 3.999 |

All 14 ends of the ten cropped heads were checked every 0.05 mm from 0 to 7 mm on their respective course sides. Across each end, 33 transverse rays span ±4 mm. The refined centreline maximum error is 0.000844 mm. An independent GLB section readback across all 14 ends found a maximum residual of 0.000820 mm against the capped rule and 2.000351 mm against the pointwise maximum. Serialized widths are 5.99957–6.00052 mm and the deepest measured vertex is 4.00036 mm.

## Corners, interfaces and silhouette

The refined main and recessed solids each have one body, Euler characteristic 2, positive volume, consistent winding and no boundary edges. The display exports split normals while preserving the solid triangles and winding. Only study boundaries are capped. The recessed sample covers the third bed, 6.5418674 m, across a 40 mm height. The original v11.1a crop stopped short of this corner. Its comparison here is a local evaluation of the prior blend and chord method. There is no head at that corner. Both planes were checked at 0.125 mm intervals through ±7 mm. Their maximum miter mismatch is 0.721 µm. The corner recesses measured 3.9990–3.9999 mm along the face normals.

The two bearing cuts at 5.36 and 7.43 m are identical to v11.1a as polygons. Reclosing the clipped stepped section gives areas of 2.249952 and 2.656876 m², maximum boundary differences of 0.211 and 0.495 µm, and zero area outside 15 µm. The original full-source independent check in the ledger used differently rounded cut planes and measured 0.5395 µm. These checks apply to the local cuts only.

**Integration constraint.** A vertical side cut against an untouched stepped neighbour can differ by 66.89 mm. This closed study must not be spliced directly into the old slab geometry. Any future integration needs a shared station profile through adjoining returns and fresh checks at protected interfaces. No such integration is included here.

![Silhouette difference localized by screen row](plates/silhouette.png)

The matched 600 × 720 mask reproduces 3,709 changed pixels of 270,621 (1.371%) in v11.1a. Of these, **819 pixels in rows 77–78** are the top closure visible against an open reference. Removing the study closures on both continuous variants isolates the exposed edges. v11.1a then changes 2,890 of 269,802 pixels (1.071%). v11.1b changes 2,866 of 269,833 (1.062%), gaining 1,369 and losing 1,497. The largest side changes are on the expanding and receding flanks around projected rows 94–211 and 484–610. The bounded display changes zero pixels. Comparing the two continuous variants directly gives 184 changed pixels, consistent with removal of the blend at the outer edges. Mask counts · Closure controls

## Visual evidence

Each plate uses clay, fresh sandstone and weathered sandstone in that order. Columns share the same orthographic camera, exposure and light rig. The near and far clipping planes are fixed. The platform controls deliberately reuse the untouched stepped asset in both continuous columns. They show which real transitions remain protected. The bounded-normal column is a diagnostic display skin throughout.

![Projecting return under diffuse daylight](plates/return-diffuse.webp)

| View | Diffuse daylight | Raking daylight |
| --- | --- | --- |
| Projecting return | [Plate](plates/return-diffuse.webp) | [Plate](plates/return-raking.webp) |
| Head and bed macro | [Plate](plates/head-diffuse.webp) | [Plate](plates/head-raking.webp) |
| Above receding flank | [Plate](plates/ledge-diffuse.webp) | [Plate](plates/ledge-raking.webp) |
| Below expanding flank | [Plate](plates/soffit-diffuse.webp) | [Plate](plates/soffit-raking.webp) |
| Recessed miter | [Plate](plates/recess-diffuse.webp) | [Plate](plates/recess-raking.webp) |
| Platform ledge | [Plate](plates/guardTop-diffuse.webp) | [Plate](plates/guardTop-raking.webp) |
| Platform soffit | [Plate](plates/guardBottom-diffuse.webp) | [Plate](plates/guardBottom-raking.webp) |

## Rendering cost

| Main display crop | Triangles | WebGL geometry bytes | Median frame | Highest P95 |
| --- | ---: | ---: | ---: | ---: |
| Stepped | 1,741 | 146,244 | 16.7 ms | 16.8 ms |
| Bounded | 1,220 | 102,480 | 16.7 ms | 16.8 ms |
| v11.1a | 20,940 | 1,758,960 | 16.7 ms | 16.8 ms |
| v11.1b | 1,288 | 108,192 | 16.7 ms | 16.8 ms |

The source stations and V creases remove the need for dense intermediate rows. The continuous meshes include study closures. The other two are open reference crops. Chrome 159 on Apple M3 Pro rendered 24 measured animation intervals after four warm-up frames per return view, six material and lighting combinations. Buffer sizes were read from WebGL after upload. They exclude textures, targets and driver overhead. Display-paced frame intervals do not establish GPU headroom or full-building performance. The other views are visual checks with only two measured intervals. Camera, allocation and timing records

## Reproduction

The independent reviewer receives a separate local v11.1b-review.zip with the models, source inputs, measured sections and scripts. The PR contains the review evidence. Extract the supplied package into a separate folder named review-kit at the repository root. Run the following from that root. The pinned run used Python 3.13.1. The non-rendering check requires no browser.

```sh
python3 -m venv .venv
source .venv/bin/activate
cd review-kit
python -m pip install -r requirements.txt
bash reproduce.sh
```

For a new visual run, install the locked repository dependencies with npm ci at the repository root. Set BIJAMANDAL_CHROMIUM to a compatible local Chrome executable or install Playwright Chromium. In this directory run the following.

```sh
VIEWER_ROOT=../viewer bash reproduce.sh render
```

Use a disposable checkout because reproduction overwrites generated results. The package hash in PACKAGE.sha256 pins the compressed inputs, meshes, masks and sections. The script verifies the input and output ledgers, regenerates the geometry, verifies it again, then measures the reopened files. The archive includes the original v11.1a code as provenance, cropped control meshes, independent results and the source profile files. The larger parent models remain in their approved archive. Optional re-extraction of the recessed and platform controls uses python extract.py DIRECTORY with the two files named in inputs/parent-sha256.json.

Review results/refined-solid.glb for topology and results/refined.glb for face normals. Measured CSVs include section, joins, focus, midheads and corners. Side 0 is south and side 1 east. Native plan coordinates are east and north, elevations are positive up. GLB coordinates are east, elevation and south. Timings and pixels depend on browser and hardware.

No decision on other mouldings, carving or architecture is implied by this study.


### Reference SHA-256 values

| Item | SHA-256 |
| --- | --- |
| bijamandal_v10_0_access.py | `e8bb6bcd6c55898c4ea8be574ed5257462ebb31b3136850ace5300b55104a4ee` |
| bijamandal_v9_2_base.py | `ad0be21893a9254eb2c6e8f5f7eea36c261ca699aa45b114926ec5cea6da3b45` |
| bijamandal_v9_plan.json | `3ba6de3a3ede45a5f9f62b222da76c15280c5bcdcfc2da79fdd7530c3f9d7065` |
| quadrant-layout.json | `1aa37f13d611183d6d25b9dad4321b6e5df8f9fa4e878d00d54570a9d63d7fff` |
| refined-solid.glb | `f66d42022c6026fc9c5763132eff543d1f28d4fc819b0e27d0cbf529c8316d61` |
| refined.glb | `519ee15ab844f97147ef24995d372389c5cea725ef12e12ad6a051a1e65edb22` |
| recess-refined-solid.glb | `cc10cb6fc387ea02bd0967df8f02c1188108e83d28f6bddd323ab19f61954e90` |
| recess-refined.glb | `49e327d2cf7c597bd203d3e09e49d3d7e440c31403794d8b840636c36a24e689` |
| review-data.zip | `cebc0aa63981b7868c88551089eb787b12d0ea967f03e91d164c9b8ee1c3aed3` |
