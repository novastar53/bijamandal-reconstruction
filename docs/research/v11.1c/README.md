# H1 bearing review before continuous moulding integration

The v11.1b crop ends on plateaus. Its two accepted cuts do not establish the bearing footprints at the ends of the complete kumbha. The original kumbha station table has zero offset at both endpoints. At x = 10.175 m on the south face that puts both ends at radius 11.500000 m.

Sections through the full v11.0f H1 GLB, 10 µm inside each adjacent band, give the following results. All radii are in metres.

| Bearing elevation | Radius below | Radius above | Existing outer edge of contact |
| --- | ---: | ---: | ---: |
| 5.140000 m, khura / kumbha | 11.543648 | 11.565217 | 11.543648 |
| 8.469685 m, kumbha / kalaśa | 11.471014 | 11.530769 | 11.471014 |

Returning both lower-band endpoints to the original datum would move the contact edge inward by 43.65 mm at the lower bearing. At the upper bearing the contact edge would move outward by 28.99 mm. The changes affect the contact footprint even with course elevations held fixed.

Run `python geometry/check_v11_1c_bearings.py full-v11.0f-h1-masonry.glb` from the repository root to reproduce the sections. The source endpoint values are in `geometry/bijamandal_v10_0_access.py`.

## H1 integration checkpoint

The architectural review accepted both footprint changes subject to complete interface verification. The H1 full and web candidates now include the eight connected profiled bands from jadyakumbha through kalaśa. The retained jagatī supplies the platform controls. The exporter checks all other placements against v11.0f after decoding.

[Full bearing polygons and measurements](bearings.json) cover nine interfaces from platform to wall. [Mesh and joint measurements](h1.json) cover the eight exported bands and four cardinal passages. [Section checks](sections.json) and [retained access contacts](contacts.json) record the other geometry checks at this checkpoint. The contact table includes inherited intersections with stairs and cheeks. It compares volumes for architectural review.

The work is paused before H2/H3 propagation. On resumption, review the changed stair and cheek contact volumes, verify the H1 web readback against the full candidate, then regenerate matched views, silhouettes and benchmarks against the final H1 export. Preliminary browser output predates the last mesh cleanup. The two GLB manifests here identify the saved candidates. v10.9e remains authoritative and v11.0f remains deployed.
