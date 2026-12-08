# Evidence and modelling assumptions

The primary constraint is the surviving Bijamaṇḍal masonry and the user's approximate 51 m platform-width measurement. The 5.14 m platform height is an adopted estimate. The hypothetical superstructure uses a 23 m construction square, a 28-point rotated-square framework and a 13.8 m sanctum. The four cardinal bhadras subsume eight construction points; the resulting 20 main and 16 embedded subsidiary chains are a modelling hypothesis. Seven tiers give 252 modelled shrine positions, not a documented historical count.

The v10.0 model is 82.49 m tall (including an estimated 5.20 m missing portion of the vedibandha), with a 56.40 m total footprint and 5.14 m threshold elevation. Four entrances, 9 m portal frames, a lowered sanctum floor, and the original full platform outline are conjectural. The numerical validations in the project concern sampled geometry and exported dimensions, not construction feasibility or archaeological proof. The interior, masonry details and iconography remain incomplete.

## Comparative scholarly references

- Adam Hardy, “Dependence and Freedom in the Theory and Practice of Indian Temple Architecture” (2023), pp. 274–282, Plates 9.6–9.9. DOI: https://doi.org/10.1515/9783110979855-009. Discusses Śataśṛṅga, parivartanā and Udayeśvara's photogrammetrically analysed geometry and proportions.
- Adam Hardy, “Bhoja, Bhojpur and the Bhumija” (2014), pp. 35–55, particularly figs. 3.8–3.10 and 3.17. Compares the platform of Bijamaṇḍal with Bhojpur drawing B2 and proposes a reconstruction of the unfinished Bhojeśvara temple.
- Adam Hardy, “Hindu Temple Typologies in India: Nāgara, Drāviḍa, and Other Varieties” (2022), pp. 22–32. Discusses embedded aedicules and Drāviḍa-derived elements of Bhūmija architecture.
- Samarāṅgaṇasūtradhāra, chapter 65 (as translated and analysed in Hardy 2023). Textual rules are comparative constraints, not proof of this temple's original design.

The 305-foot report and 100-ell historical account are independent historical claims, not calibration data; the English-ell conversion is uncertain. No historical source is taken to establish the model's height precisely. The original supplied scholarly scans and photographs are omitted from this distribution.

## v10.1 cardinal bhadra study

The new work occupies the interval between the 14.14 m top of the v10.0 doorframe and the existing mahānāsī seat, which begins at approximately 23.54 m. A projecting sill and two pilasters frame a blind gavākṣa. Stepped courses above it meet the mahānāsī seat, which continues into the existing latā. The geometry reuses the earlier procedural mahānāsī study's gable and aperture profiles at a smaller scale. The same composition is rotated to the four cardinal elevations.

The blind opening, proportions, pilasters and mouldings are conjectural. The approach follows the project’s use of nested aedicules and cardinal compositions in Bhūmija comparanda, including Udayeśvara and the studies listed above. No site evidence fixes this design, and the recess is left without a sculptural subject.

The full-detail v10.1 study retains the v10.0 dimensions of 56.40 × 82.49 × 56.40 m in glTF coordinates. Each added face comprises 15 closed meshes. The lowest course begins at 14.08 m and sits above the 11.305 m design clearance used for the entrance passage. These checks concern the model geometry. The archived v10.0 GLB retains its original SHA-256 hash `879376bb73346c21f6f1c3c8031d8d43a23ab78856708bcdc3c2d9cc6f0f0a93`.

## v10.2 Bhūmija elevation hypotheses

The three hypotheses share the v10.1 base, entrance architecture, lower cardinal relief, mahānāsīs, and first bhūmi. They retain the 23 m construction square, 51 m jagatī, 13.8 m garbhagṛha and skandha widths, and 56.40 m footprint including stairs. The common first bhūmi runs from 23.65842 m to 27.29 m. The same crown rises 18.157895 m above each vedī. The surviving site evidence informs the platform estimate described above. The upper tier counts and these total heights are reconstruction hypotheses. [Research specification](https://github.com/novastar53/bijamandal-reconstruction/issues/2)

| Hypothesis | Bhūmis | Diminution per upper tier | Vedī | Vedī foot | Skandha | Total height |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| H1 · Udayeśvara comparison | 7 | ⅜ bhāga | 1⅛ bhāga | 62.70 m | 64.33 m | 82.49 m |
| H2 · Śataśṛṅga tier rule | 7 | ¼ bhāga | 1½ bhāga | 65.42 m | 67.60 m | 85.76 m |
| H3 · Saptaratha-navabhūma comparison | 9 | ¼ bhāga | 2 bhāgas | 75.23 m | 78.13 m | 96.29 m |

- **H1 uses comparative inference.** Hardy reads a ⅜-bhāga diminution and a 1⅛-bhāga vedī in his measured analysis of Udayeśvara at Udayapur. The inherited v10.1 elevation uses those values. [Hardy (2023), pp. 280–282 and Plates 9.8–9.9](https://doi.org/10.1515/9783110979855-009)
- **H2 uses a textual prescription for the upper tiers.** The Śataśṛṅga passage gives a second bhūmi of five bhāgas, a quarter-bhāga reduction in the following tiers, and a 1½-bhāga vedī. This study applies those vertical values to the existing Bijamaṇḍal reconstruction. [Samarāṅgaṇasūtradhāra, Chapter 65, vv. 109–119](https://www.wisdomlib.org/hinduism/book/samarangana-sutradhara-sanskrit/d/doc411717.html)
- **H3 combines comparative inference and a selected textual rule.** The nine-tier study is a comparative saptaratha-navabhūma hypothesis inspired by the Siddheśvara temple at Nemawar and the Uṇḍeśvara temple at Bijolia. It uses the tier and vedī values in the Sarvāṅgasundara passage while retaining the established 23 m construction square, plan, and crown. The text’s 24-part plan and its other design prescriptions fall outside this hypothesis. [Krishna Deva (1975), pp. 101, 106–107 and Plates 24–26 and 42](https://doi.org/10.5281/zenodo.4287069) · [Samarāṅgaṇasūtradhāra, Chapter 65, vv. 131–140](https://www.wisdomlib.org/hinduism/book/samarangana-sutradhara-sanskrit/d/doc411717.html)

Each model starts its second bhūmi at five bhāgas and subtracts the selected diminution once per subsequent tier. The height is the fixed first-bhūmi top plus the upper tiers and vedī in units of 55.2/38 m, plus the common crown. The upper tiers and vedī are generated from section profiles. The existing quadratic retreat is normalized over each tower’s span, with width factors distributed from 0.96 to 0.60 across its upper tiers. The latā repeat count follows the ratio of upper tiers to the six in v10.1, giving 10 repeats per face in H1/H2 and 13 in H3. These choices for the transition, taper and latā density are modelling assumptions. The crown retains its mesh proportions and moves vertically as a unit.

The [same-scale south elevations](figures/v10.2-elevations.png) compare all three hypotheses with v10.1. The [numerical verification](../geometry/verification/v10.2/) includes 409 sampled upper sections each for H1 and H2 and 545 for H3. The minimum exposed chain clearances are 0.439, 0.440, and 0.442 m respectively. The smallest sampled clearance between the chains and the cardinal relief envelopes is 1.541 m. The section checks establish positive core attachment, zero sampled exposed overlap, and full coverage by the vedī seat. Export checks verify shared meshes and placements, the first-bhūmi joint, fixed crown and skandha dimensions, and total heights. The clearance checks use sampled sections and conservative relief envelopes. They leave unsampled collisions, structural feasibility, and the historical tier count unresolved.

## v10.3 kūṭastambha review study

These studies propose a principal kūṭastambha and an independently parameterized embedded nandī. The review models occupy bhūmis 6 and 7 in the northeast quadrant of H1, H2, and H3. They use the archived tier elevations, ratha azimuths, radial centerlines, and quadratic retreat. The complete models and v10.2 verification files are the comparison baseline. [Research specification and review gate](https://github.com/novastar53/bijamandal-reconstruction/issues/4)

### Measured comparative proportions

In Hardy's analysis of the Udayeśvara elevation, the five bhāgas of the second bhūmi comprise 2½ bhāgas for the kūṭa, 1¾ for the shaft, and ¾ for the pillar mouldings. The principal design carries over the corresponding 50%, 35%, and 15% subdivision. The split within the 15% between the plinth and capital is a modelling choice. The 50:35:15 ratio comes from a comparative monument. This study has no equivalent measurement from Bijamaṇḍal. [Hardy (2023), p. 282 and Plate 9.9](https://doi.org/10.1515/9783110979855-009)

### Comparative inferences

Udayeśvara is the primary guide for the alternation of pillars and miniature crowns across the Bhūmija tower, as well as the use of gavākṣa forms. The review translates that architectural hierarchy into a shaft framed by pilasters, a stepped capital, and a compound roof with eaves, paired pavilion forms, and a ribbed crest. Goṇḍeśvara at Sinnar is a secondary comparison for the repetition of aedicules and for reading the tall shrine forms as parts of the tower and wall. The new roof registers use rectilinear steps and retain the project's inherited tower curve. [Krishna Deva (1975), pp. 98–99 and 103–104, Plates 11–16 and 33–34](https://doi.org/10.5281/zenodo.4287069) · [Hardy (2007), Fig. 35](https://easaa.org/wp-content/uploads/2018/01/05-Hardy.pdf#page=15)

### Conjectural details

The number and spacing of the roof registers, placement of the pavilions, blind arches, ribbed crest, and bearing shapes are design studies. At a normalized height of 1 m, the principal measures 0.49 m wide by 0.43 m deep. The subsidiary measures 0.29 m wide by 0.31 m deep and uses two roof registers, a simpler front, and a broader rear seat relative to its width. Its independent roof, shaft, and moulding shares are 53%, 30%, and 17%. The relief fields remain unfigured.

### Slenderness and geometric verification

The archived `P` profile governs the roof half, `S` varies the shaft and capital through the lower half, and `Q` supplies a common stepped plan. The v10.2 generator multiplies each horizontal profile by both the quadratic tower taper and a per-tier width factor trending from 0.96 to 0.60. The two factors reduce the principal eave width relative to its height by about 41–50% from bhūmi 2 to the last bhūmi. That is a measured change in the model. The historic target width remains uncertain.

The trial restores 30% of the separate tier-width reduction for principals and 10% for the embedded nandīs. Its eave depth stays at the archived value and its centerline follows the original ratha at every elevation. These widths are candidates for review.

| Hypothesis | Bhūmi 2 principal width ÷ height | Last bhūmi | Archived last-tier ratio | Trial last-tier ratio |
| --- | ---: | ---: | ---: | ---: |
| H1 | 0.365 | 7 | 0.216 | 0.260 |
| H2 | 0.365 | 7 | 0.182 | 0.218 |
| H3 | 0.367 | 9 | 0.204 | 0.245 |

The final column is an eave calculation throughout the tower. The 3D placement tests cover bhūmis 6 and 7. Those tiers contain five principals and four embedded nandīs per quadrant. The study checked 242 horizontal sections per hypothesis. Actual triangle sections provide the load-bearing footprints used for core attachment. Convex envelopes of the visible parts and conservative latā envelopes are used for separation checks. All nine modeled rathas have exposed envelopes at every sampled height. Adjacent tiers share bearing footprints at the joint.

| Hypothesis | Minimum chain clearance | Minimum latā clearance | Minimum core attachment area | Minimum tier bearing area |
| --- | ---: | ---: | ---: | ---: |
| H1 | 0.492 m | 1.475 m | 0.0108 m² | 0.0299 m² |
| H2 | 0.498 m | 1.490 m | 0.0108 m² | 0.0309 m² |
| H3 | 0.460 m | 1.761 m | 0.0247 m² | 0.0546 m² |

The isolated principal and nandī have 26 and 17 closed stone parts respectively. Sampled positive overlaps connect every part to its assembly. The quadrant checks establish positive sampled attachment and clearance, and confirm coincident bearings within a 0.0000001 m tolerance. Unsampled interferences, the first-bhūmi and vedī junctions, terminal H3 placement, structural performance, and the final treatment of the component silhouettes remain open for review. [Geometric verification](../geometry/verification/v10.3-review/)

### Review renders and models

- [Isolated front, side, and oblique orthographic views](figures/v10.3-isolated-components.png)
- [Matched v10.2 and v10.3 quadrant views](figures/v10.3-quadrant-baseline-comparison.png)
- [Two-bhūmi quadrants of H1, H2, and H3](figures/v10.3-quadrant-hypotheses.png)

Run `python geometry/study_v10_3_kutastambhas.py isolated` for the component stage, or run it with `quadrants` for the two-bhūmi studies. Each stage writes the GLBs, plates and check data to `viewer/generated/v10.3-review/` by default. Use **Open local GLB** in the existing viewer to examine the meshes. Integration into the complete hypotheses follows review.
