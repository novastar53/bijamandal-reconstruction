# v11.1c moulding topology correction

Independent review of [PR #76 at fb5450f](https://github.com/novastar53/bijamandal-reconstruction/tree/fb5450f3aec755675ce7385f8debc0b43fe35964/docs/research/v11.1c) found 44 exact opposing triangle pairs in each full and optimized model. The faces occur at horizontal internal loft partitions. The approved v11.0f sources and the six fb5450f candidates retain their original bytes. Their [original export manifests](../) remain available for comparison.

| Band | Opposing pairs removed | Four-face edges before → after welding |
| --- | ---: | ---: |
| Khura | 8 | 16 → 0 |
| Kumbha | 8 | 16 → 0 |
| Kalaśa | 28 | 56 → 0 |

The generator cancels the paired faces in the final float32 band meshes and shares indices only at exactly equal positions. It rejects ambiguous groups, faces on external caps, and repairs that leave an open or inconsistently wound solid. The comparison reopens every GLB, checks exact-coordinate triangle uniqueness and edge incidence, and matches each surviving triangle and its winding to fb5450f. It also verifies all placement transforms and all other decoded meshes, including the other five moulding bands. The standalone repaired bands keep their exact bounds and differ in signed volume by at most 2.28 × 10⁻¹³ m³. [Decoded six-export audit](topology.json) · [Band bounds and volumes](band-volumes.json)

## Architectural checks

All nine resampled H1 bearing footprints match the fb5450f measurements in both formats. The khura–kumbha and kumbha–kalaśa contacts each report 481.121833 m². Four 2.600 m clear strips pass the original clearance schedule. The 53,704 groove samples reproduce the previous maximum residual of 0.00218 mm and the broader head-to-bed junction. Both H1 formats pass closure, winding, degenerate-face and self-intersection checks. Full H1 also passes 394 section samples and 300 band-to-access intersection tests, with the same 28 occupied pairs and measured intersection volumes. [Full H1 audit](h1.json) · [Decoded web H1 audit](h1-web.json) · [Full bearings](bearings.json) · [Web bearings](bearings-web.json) · [Sections](sections.json) · [Access contacts](contacts.json)

## Reproduction

Use the repository's pinned Python and Node environments with Manifold3D 4.0.0 and PyMeshLab 2025.7.post1 for generation and the H1 mesh audit. Set the paths below to the approved v11.0f review archive, the approved v10.9e full H1 GLB, the fb5450f exports, and a fresh output directory.

~~~sh
mkdir "$CORRECTED"
mkdir "$CORRECTED/bands"
python geometry/build_v11_1c_mouldings.py "$CORRECTED/bands"
for h in h1 h2 h3; do
    node scripts/export-v11.1c-mouldings.mjs "$APPROVED_V110F" "$CORRECTED/bands" "$CORRECTED" "$h"
done
node scripts/check-v11.1c-exports.mjs "$CORRECTED" h1 h2 h3 --against "$ORIGINAL_V111C" --report "$CORRECTED/topology.json"
python geometry/audit_v11_1c_h1.py "$CORRECTED/full-v11.1c-h1.glb" "$CORRECTED/h1.json"
python geometry/verify_v11_1c_interfaces.py "$APPROVED_V110F/full-v11.0f-h1-masonry.glb" "$APPROVED_V109E_H1" "$CORRECTED/full-v11.1c-h1.glb" "$CORRECTED/bearings.json"
python geometry/check_v11_1c_sections.py "$CORRECTED/full-v11.1c-h1.glb" "$CORRECTED/sections.json"
python geometry/check_v11_1c_contacts.py "$APPROVED_V110F/full-v11.0f-h1-masonry.glb" "$CORRECTED/full-v11.1c-h1.glb" "$CORRECTED/contacts.json"
~~~

The exact-coordinate export checker rejects the original fb5450f model. The corrected derivative checksums are in this directory. The six corrected GLBs and their review materials are available in the local review package. PR #76 remains a draft for independent and architectural review. Carving is on hold.
