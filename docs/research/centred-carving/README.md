# Centred kumbha carving on H2 and H3

The placement accepted on H1 at `42acd22` is applied to the corresponding south kumbha field on H2 and H3. Three incised lozenges, each 140 × 70 mm, have 250 mm pitch and 110 mm clear spacing. The motif is a conjectural decorative convention. Its historical presence on this masonry is unverified.

The generator opens each checksum-pinned full or web substrate from the final v11.1c correction. Coordinates identify the corresponding host triangle. The four actual boundary vertices of the two adjoining coplanar triangles determine the mid-height and horizontal midpoint on the inclined face. All four calculations give the accepted H1 placement because the hypotheses share this stone geometry.

| Candidate | Left / right (mm) | Above / below (mm) | Tip depths (mm) | Other placements preserved |
| --- | --- | --- | --- | ---: |
| H2 | 378.832 / 378.832 | 262.131 / 262.131 | 7.99953 at all three tips | 1,177 |
| H3 | 378.832 / 378.832 | 262.131 / 262.131 | 7.99953 at all three tips | 1,249 |

Each pair below shows the corrected substrate on the left and the carving on the right.

| Model | Elevation | Frontal diffuse | Frontal raking | Oblique raking |
| --- | --- | --- | --- | --- |
| H2 | [Elevation](h2/elevation-diffuse.webp) | [Diffuse](h2/return-diffuse.webp) | [Raking](h2/return-rake.webp) | [Oblique](h2/junction-rake.webp) |
| H3 | [Elevation](h3/elevation-diffuse.webp) | [Diffuse](h3/return-diffuse.webp) | [Raking](h3/return-rake.webp) | [Oblique](h3/junction-rake.webp) |

Each reopened full band retains its original vertices, all oriented faces outside the host patch, its exact bounds and four bodies. The replacement covers the host footprint without overlap. After exact-coordinate welding, both bands pass closure, winding, duplicate-face and degeneracy checks. MeshLab found zero self-intersecting faces. The decoded carved mesh digest matches the accepted centred H1 mesh in every full and web candidate. All other mesh digests and placement transforms match the corresponding substrate. [H2 geometry](h2/geometry.json) · [H3 geometry](h3/geometry.json) · [H2 checksums](h2/exports.json) · [H3 checksums](h3/exports.json)

To reproduce each candidate set `H` to `h2` or `h3` and provide an output directory whose `substrate` entry points to the corrected v11.1c archive.

~~~sh
node scripts/study-h1-carving.mjs "$OUT/substrate" "$OUT" centred "$H"
python geometry/audit_h1_carving.py "$OUT" --centred --hypothesis "$H"
node scripts/render-v11.1c-mouldings.mjs "$OUT/substrate" "$OUT" "$H" "docs/research/centred-carving/$H/views.json"
~~~

The full and web candidates await architectural review. v11.0f remains deployed and v10.9e remains authoritative.
