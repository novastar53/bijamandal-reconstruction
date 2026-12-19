# H1 south kumbha carving study

**Placement decision requested.** The motif, spacing and depth have passed review for this H1 study. The left panel shows the submitted arrangement and the right panel shows the centred alternative. Both use the same camera and lighting. The motif remains a proposed decorative convention with unverified historical placement.

![Corner-weighted and centred H1 carving under raking light](centred/return-rake.webp)

| Margin on the inclined stone face | Corner-weighted | Centred |
| --- | ---: | ---: |
| Left | 598 mm | 379 mm |
| Right | 168 mm | 379 mm |
| Below | 135 mm | 262 mm |
| Above | 389 mm | 262 mm |

The original placement draws the group toward the lower bed and the southeast return. The alternative centres the group between the beds and balances its side margins at motif mid-height, taking account of the sloping right edge. This moves the group 219 mm left and 127 mm up the inclined face. The generator retriangulates the two coplanar triangles spanning the field and preserves its outer boundary. The internal diagonal has no role in the design.

Both full and web alternatives use the final verified substrate. Their carved meshes match after decoding and all 1,177 other placements are preserved. The centred patch covers the source field in projection. The exact-coordinate welded band is closed, consistently wound and free of duplicate, degenerate and self-intersecting faces. The reopened tip depths are 7.99953 mm. [Diffuse comparison](centred/return-diffuse.webp) · [Oblique raking comparison](centred/junction-rake.webp) · [Centred measurements](centred/geometry.json) · [Export hashes](centred/exports.json)

To generate the alternative, pass `centred` as the third argument to the generator and use a separate output directory. The audit accepts `--centred` and reads the verified source from the output directory's `substrate/` path.

## Original H1 study

![Matched south face under raking light](return-rake.webp)

The field is on the south-facing flank near the southeast return. The three centres sit at native x = 10.53, 10.78 and 11.03 m, at elevation approximately 6.115 m. Each lozenge spans 140 × 70 mm in the inclined face plane. Four planar facets meet at a point 8 mm inward along the face normal. The 250 mm pitch leaves 110 mm of plain stone between cuts. This spacing lets the masonry joints and the carving read separately in the close view. The study treats this single stone field.

[Full elevation](elevation-diffuse.webp) · [Diffuse face detail](return-diffuse.webp) · [Close raking detail](junction-rake.webp)

## Substrate and export checks

The carving generator uses the final full and web H1 substrates from revision `6e9ad90`. It verifies each file against the SHA-256 confirmed by the final independent review before editing any geometry. [Input and output hashes](exports.json)

One plain triangle of the corrected kumbha receives the three recesses. The patch retains its entire triangular perimeter, and the nearest incision rim is 76.26 mm inside that perimeter. Every original vertex, all other oriented triangles of this band, and the remaining 1,177 mesh placements and their transforms are preserved. The modified field lies clear of the course joints, both bearing planes, the entrance and the returned corner.

Reopening the full export gave a measured depth of 7.9996 mm at all three tips and 39.176 cm³ of stone removed. The change adds 15 vertices and 30 net triangles. The band retains four bodies and its exact bounding box. After exact-coordinate welding it passes closure, winding, duplicate-face and degeneracy checks. MeshLab reported zero self-intersecting faces. The full and web exports decode to the same carved mesh digest. [Geometry readback](geometry.json) · [Matched desktop captures and frame measurements](h1-browser.json)

## Reproduce

The local study directory contains the pinned GLBs under `substrate/`. With the project dependencies, Trimesh and PyMeshLab installed, run from the repository root.

~~~sh
node scripts/study-h1-carving.mjs "$STUDY/substrate" "$STUDY"
python geometry/audit_h1_carving.py "$STUDY"
node scripts/render-v11.1c-mouldings.mjs "$STUDY/substrate" "$STUDY" h1 docs/research/h1-carving/views.json
~~~

The candidate files are `full-h1-carving.glb` and `web-h1-carving.glb`. H2 and H3 await architectural review of this H1 study. v11.0f remains deployed and v10.9e remains authoritative.
