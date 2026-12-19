# H1 south kumbha carving study

**Review decision requested.** Do the spacing and depth of three incised lozenges suit a single kumbha course under diffuse and raking light? The motif and dimensions are a proposed modelling convention. Its use on the historical masonry is unverified.

![Matched south face under raking light](return-rake.webp)

The field is on the south-facing flank near the southeast return. The three centres sit at native x = 10.53, 10.78 and 11.03 m, at elevation approximately 6.115 m. Each lozenge spans 140 × 70 mm in the inclined face plane. Four planar facets meet at a point 8 mm inward along the face normal. The 250 mm pitch leaves 110 mm of plain stone between cuts. This spacing lets the masonry joints and the carving read separately in the close view. The study treats this single stone field.

[Full elevation](elevation-diffuse.webp) · [Diffuse face detail](return-diffuse.webp) · [Close raking detail](junction-rake.webp)

## Substrate and export checks

The GLBs in the corrected-review directory had been regenerated since independent review. The reviewed full and web H1 files were reconstructed using the independent review's saved band arrays and the pinned parent exports. Both reconstructed files reproduced the independently recorded file SHA-256 values exactly. The generator checks these two hashes on every run. [Input and output hashes](exports.json)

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
