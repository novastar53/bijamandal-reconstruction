# H1 bearing review before continuous moulding integration

The v11.1b crop ends on plateaus. Its two accepted cuts do not establish the bearing footprints at the ends of the complete kumbha. The original kumbha station table has zero offset at both endpoints. At x = 10.175 m on the south face that puts both ends at radius 11.500000 m.

Sections through the full v11.0f H1 GLB, 10 µm inside each adjacent band, give the following results. All radii are in metres.

| Bearing elevation | Radius below | Radius above | Existing outer edge of contact |
| --- | ---: | ---: | ---: |
| 5.140000 m, khura / kumbha | 11.543648 | 11.565217 | 11.543648 |
| 8.469685 m, kumbha / kalaśa | 11.471014 | 11.530769 | 11.471014 |

Returning both lower-band endpoints to the original datum would move the contact edge inward by 43.65 mm at the lower bearing. At the upper bearing the contact edge would move outward by 28.99 mm. The changes affect the contact footprint even with course elevations held fixed.

Run `python geometry/check_v11_1c_bearings.py full-v11.0f-h1-masonry.glb` from the repository root to reproduce the sections. The source endpoint values are in `geometry/bijamandal_v10_0_access.py`.

The architectural decision needed is whether to accept those changes in contact footprint or specify a local bearing treatment that departs from the source profile. The integrated H1 model, H2/H3 propagation, matched views and full-model performance comparisons are pending that decision.
