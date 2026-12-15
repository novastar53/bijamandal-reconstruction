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

## v10.3b review refinement

The revised principal keeps the 50:35:15 division. A continuous curved roof carries domed miniature pavilions and a central row of gables with recessed fields and projecting archivolts. The independently proportioned nandī has a fuller exposed shoulder, a framed shaft, and two gabled pavilions. The trial width recovery remains 30% for the principal and 10% for the nandī. The refinements deepen the relief locally at the inherited ratha centerlines. The archived taper, base, tier elevations, and three reconstruction heights supply the fixed geometry for review. [Draft PR #5](https://github.com/novastar53/bijamandal-reconstruction/pull/5)

Hardy's measured Udayeśvara division remains the source for the principal's vertical proportions. His photograph of domed kūṭas grouped within the miniature śikharas and Tichit's account of curvilinear miniature superstructures inform the new silhouette. Goṇḍeśvara remains the secondary comparison. The exact curve, number and placement of pavilions, gable profiles, relief depth and degree of nandī emergence are conjectural. [Hardy (2023), p. 282](https://doi.org/10.1515/9783110979855-009) · [Hardy (2009), Fig. 3](https://www.cardiff.ac.uk/__data/assets/pdf_file/0006/1344345/Dravida-Temples-in-the-Samaranganasutradhara-by-Adam-Hardy.pdf#page=3) · [Tichit (2012), p. 4](https://www.persee.fr/doc/arasi_0004-3958_2012_num_67_1_1770?pageId=T1_4) · [Krishna Deva (1975), pp. 103–104](https://doi.org/10.5281/zenodo.4287069)

### Actual embedment

The horizontal plates compare the same stone sections in v10.2, the initial v10.3 trial (v10.3a), and v10.3b. The plots cut the archived core and the actual shrine triangles and show the exposed and embedded areas. The four nandīs average about 51–52% exposed at the shaft cut in the revised studies, up from about 41% in v10.3a. At the roof cut their exposed share rises from about 29% to 41–42%. These percentages describe the two selected horizontal cuts in H1 bhūmi 6 and H3 bhūmi 9. [H1 horizontal sections](figures/v10.3b-h1-horizontal-embedment.png) · [H3 horizontal sections](figures/v10.3b-h3-horizontal-embedment.png)

### Clearance and junctions

The northeast-quadrant tests cover bhūmi 2 in all three hypotheses, bhūmis 6–7 in H1 and H2, and bhūmis 8–9 in H3. The 4,522 sampled planes include regularly spaced heights, structural profile breaks, and cuts at the limits, interiors, and projected extrema of decorative meshes. Each tested tier schedules 324 decorative placements. The smallest sampled chain clearance is 0.209 m, the smallest cardinal relief-envelope clearance is 1.196 m, and the smallest sampled core attachment is 0.0107 m². All three new-to-new tier joints retain matching bearings.

The standard first-bhūmi bearing overhung the retained stone by up to 0.0894 m². The standard vedī bearing overhung by up to 0.00052 m². The trial now fits just the end faces at those retained interfaces, blending back into the existing collar. All 54 fitted or already supported seats have complete coverage within the 0.0000001 m² tolerance at the checked archived contact sections. The greatest archived plane difference is 2.7 µm. The bearing checks use cuts 20 µm inside the archived cap faces to avoid slicing directly on a triangulated plane. These are geometric checks on selected quadrants and planes. Unsampled interference and structural performance remain outside the review. [Verification records](../geometry/verification/v10.3b-review/)

### Review renders

- [Isolated orthographic front, side, and oblique views](figures/v10.3b-isolated-components.png)
- [Retained bhūmi 1 and revised bhūmi 2](figures/v10.3b-first-bhumi-junction.png)
- [H1 bhūmis 6–7](figures/v10.3b-h1-bhumis-6-7.png), [H2 bhūmis 6–7](figures/v10.3b-h2-bhumis-6-7.png), and [H3 bhūmis 8–9](figures/v10.3b-h3-bhumis-8-9.png), each with the retained vedī

Run `python geometry/study_v10_3b_kutastambhas.py all` with the v10.2 full-detail GLBs in `viewer/generated/`. The script writes the review meshes, figures, and measurements to `viewer/generated/v10.3b-review/`. Integration into the complete models follows review. The Gaussian splat and archaeological wireframe overlay follow their separate track.

## v10.3 full-model integration

After review, the v10.3b principal kūṭastambhas and embedded nandīs were placed on all 36 rathas above the first bhūmi in each hypothesis. The original v10.2 meshes supply the base, first bhūmi, tower core, cardinal relief, vedī and crown. The new components follow the inherited centerlines, tier elevations and taper. Each hypothesis retains its own v10.2 dimensions. The northeastern quadrant supplies geometry for four rotated instances, with the trial bearing faces fitted to the retained first-bhūmi and vedī surfaces.

| Hypothesis | Full height | Refined components | Sampled clearance planes | Retained-interface seats checked |
| --- | ---: | ---: | ---: | ---: |
| H1 | 82.49 m | 216 | 3,011 | 72 |
| H2 | 85.76 m | 216 | 3,012 | 72 |
| H3 | 96.29 m | 288 | 4,014 | 72 |

The exported models preserve the 56.40 m maximum footprint, all archived tier heights, and the vertices, faces, vertex colors and placement of every retained mesh. The 10,037 sampled planes cover all revised tiers and include decorative extrema. The smallest sampled gap between shrine chains is 0.209 m. Minimum sampled clearance from the cardinal relief envelopes is 1.196 m, and the minimum sampled core attachment is 0.0107 m². Exposed components stay inside their own quadrants at the sampled heights. The 216 retained-interface seats were checked against the archived stone in all four quadrants and have full coverage within tolerance. The faces at each joint between revised tiers match. These results are sampled geometric checks. Structural feasibility and archaeological attribution remain open. [Integration checks](../geometry/verification/v10.3/) · [Matched full elevations](figures/v10.3-full-elevations.png)

The viewer includes the v10.2 elevation hypotheses alongside the v10.3 integrated models. It can display them with the same scale and datum, and the refined kūṭastambhas have a dedicated layer. The Meshopt derivatives preserve the refined shrine geometry and share it across rotational instances.

## v10.4 gavākṣa component study under review

Hardy's *Parts and Wholes: The Story of the Gavākṣa*, pp. 65–84, is the source for this study. Figure 48 documents the Bijamaṇḍal latā fragment and Figure 34 documents a surviving pipal-leaf relief. Figures 24e and 49 inform the comparative linear gavākṣa and interlocking jāla geometry. Figure 33 is a comparative source for the border and mouldings at Un. The proposed normalized grid was checked against Figure 49. The chosen Bézier curves, relief depths and backing dimensions are model trials. The independent prototypes have no approved physical scale or placement. The v10.3 H1–H3 models remain the reconstruction baseline. [Research specification](https://github.com/novastar53/bijamandal-reconstruction/issues/6) · [Study, measurements and review plates](v10.4-gavaksha-study.md)

### v10.4b flat morphology under review

The accepted comparative grid and backing now carry a broader connected ornament with recessed crest curls, designed partials and joined course bays. Figures 34 and 48 are archaeological references for the surviving Bijamaṇḍal motifs. Figures 24e and 49 support the comparative geometry and mask analysis. The figures do not establish physical depth. The 0.34 u relief and bevel remain conjectural. The revised flat study is the review gate before any curved latā prototype. [Review specification #8](https://github.com/novastar53/bijamandal-reconstruction/issues/8) · [Morphology, mask comparison and sensitivity checks](v10.4b-gavaksha-review.md)

### v10.4c curved cardinal latā prototypes under review

The v10.4b flat panel and independent pipal leaf were architecturally accepted. The v10.4c studies apply the approved Bézier ornament and 12:4:2:6:1 grid to one east cardinal face in each v10.3 hypothesis. They retain the existing tower curvature, spine, rails, mahānāsī seat and vedī. The physical scaling follows the inherited taper. The constant and width-proportional pitch schedules share the same repeat counts and remain alternatives for review. The fragment and comparative drawing do not prescribe the vertical schedule, provisional 0.34 u peak or terminal mouldings. [Curved study specification](https://github.com/novastar53/bijamandal-reconstruction/issues/9) · [Comparison, sections and numerical verification](v10.4c-curved-lata-study.md)

### v10.4c density selection and integrated review

The width-proportional phase, curved backing, rails, and terminal interfaces were accepted. The comparative density study selects 54, 58 and 74 repeats for H1, H2 and H3 because their transformed motif ratios approximate the 6:4 relation of the accepted flat design. These counts are modelling choices. The revised jāla is instanced on four cardinal faces in each review model. The v10.3 architecture and numerical records supply the retained baseline. The revised full assemblies await review before deployment. [Density trials, integration and verification](v10.4c-density-integration.md)

### v10.4c architectural acceptance

The accepted reconstruction retains 54, 58 and 74 repeats for H1, H2 and H3, respectively, with width-proportional pitch and provisional 0.34 u relief. All three heights, the physical base, taper, cardinal rails and terminal interfaces carry through from the reviewed models. The production viewer opens on v10.4c H1 and retains the v10.3 and v10.2 hypotheses as archives. The repeat counts remain comparative design choices. [Final architectural review](https://github.com/novastar53/bijamandal-reconstruction/pull/12)

### v10.5 mahānāsī and cardinal shrine study under review

The first study compares an onion-framed monumental gavākṣa and embedded barrel-roofed śālā against the accepted v10.4c cardinal face. Hardy's Un and Udayeśvara figures supply comparative morphology and relationships. The Bijamaṇḍal latā fragment and catalogue entries provide evidence of the site's carved fabric while leaving the monumental aperture and its iconography unresolved. The first shallow and deep bowl trials are independent of the production models. [Evidence, component drawings and contextual studies](v10.5-mahanasi-study.md)

### v10.5b monumental mahānāsī refinement under review

**Direct evidence.** The surviving Bijamaṇḍal latā carving and published pipal-leaf ornament establish local relief vocabulary. The associated evidence for the shape of the monumental aperture, the identity of the finial and the contents of the recess remains unresolved. [Bijamaṇḍal catalogue and published fragments](v10.5-mahanasi-study.md#direct-evidence-from-bijamaṇḍal)

**Comparative evidence.** Hardy's Figure 24g informs the recurving onion apex, sculptural mask, paired lateral extensions, profiled archivolts and continuous foliage. The Un and Udayeśvara comparisons inform the barrel-body placement, projecting supports and relationship to the latā and the first-bhūmi shrines. The silhouette plate registers approximate landmarks from Figure 24g and shows the differences from both earlier model stages. [Comparative sources and silhouette](v10.5b-mahanasi-review.md#evidence-and-interpretation)

**Conjecture.** The exact carving, bed joints, profile dimensions and latā collar remain review choices. The unfigured bowl and its 0.132 u depth retain the accepted v10.5 geometry for this trial. The east-face H1 fit is documented against the complete v10.4c archive, including the retained seat, backing and neighbouring kūṭastambhas. [v10.5b review, sections and numerical verification](v10.5b-mahanasi-review.md)

### v10.5c aperture and ornamental annulus study under review

The accepted v10.5b component library supports three aperture trials at the same placement and 0.132 u provisional recess depth. A preserves the existing opening. B is the intermediate trial at 0.36 u width and 0.595 u crown. C uses a 0.28 u width and 0.510 u crown as a comparative fit to the inner rim in Hardy's Figure 24g. The Figure 33 photograph of Un informs the layered rim and continuous foliage. The surviving Bijamaṇḍal fragments support the site's relief vocabulary and leave the monumental aperture, recess depth and contents unresolved. The redesigned annulus, scaled throat and unfigured recess are study choices. [Specifications and source comparison](v10.5c-mahanasi-apertures.md) · [GitHub issue #17](https://github.com/novastar53/bijamandal-reconstruction/issues/17)

### v10.5c aperture acceptance and v10.5d integrated review

Architectural review selected B at 0.360 u width, a 0.595 u crown and a 2.010 m oval with an unfigured 0.132 u recess. The accepted carving remains a comparative interpretation of the monumental gavākṣa and embedded shrine, informed by Hardy's Figures 24g and 33. The documented Bijamaṇḍal fragments support the surviving relief vocabulary and leave the monumental opening and contents unresolved. A and C remain archived as component studies. The integrated review applies B to all twelve cardinal faces while preserving the v10.4c seats, base, taper, tiers and jāla. Fourfold repetition and the exact carving and aperture dimensions remain modelling choices. [Aperture review](v10.5c-mahanasi-apertures.md) · [Integrated review and verification](v10.5d-mahanasi-integration.md)

### v10.5d architectural acceptance

The twelve B assemblies passed final architectural review. The production catalogue uses v10.5d H1 as its default and preserves the eleven earlier web models. The accepted mahānāsī uses the 0.360 u aperture, 0.595 u crown, 2.010 m oval and unfigured 0.132 u recess on all four cardinal faces of each hypothesis. The comparative interpretation and unresolved dating and attribution of site fragments carry through from the aperture study. [Final architectural review](https://github.com/novastar53/bijamandal-reconstruction/pull/20)

### v10.6a jaṅghā inventory and pipal trial under review

The wall study records the released common jaṅghā, cardinal bhadras, corner karṇas, intermediate pratirathas, re-entrant nandīs, niche frames and intervening fields. Udayeśvara supplies the primary comparative wall hierarchy. Gondeśvara supplies an independent comparison for smaller framing and ornament. The documented Bijamaṇḍal leaf and pilastered fragment supply direct evidence for relief vocabulary. Their exact original placements remain unresolved. This trial reuses the approved v10.4b pipal relief on two shaft faces in one local quadrant. The placement and scale are conjectural and the existing niche fields remain unfigured. [Inventory, sections and quadrant study](v10.6a-jangha-study.md)

### v10.6d jaṅghā quadrant under architectural review

The accepted v10.6c single pipal waist retains 55% of the usable karṇa face and 35% of the usable pratiratha face. The surviving Bijamaṇḍal carving in Hardy's Figure 34 and the NMMA fragment catalogued with pilaster framing establish local relief and framing vocabulary. Udayeśvara informs the shaft treatment and alternation of pediments, with secondary comparisons from Un and Gondeśvara. The integrated facings, gable envelopes, mouldings, deeper recess and ten-bay arrangement are comparative and conjectural choices in this local study. The original sites of the documented fragments and the original recess depths remain unresolved. Figures are deferred, and the archived base, wall shell, elevation boundaries, three heights and approved superstructure are preserved. [Evidence, measured profiles, dispositions and renders](v10.6d-niche-quadrant-study.md)

### v10.6e full jaṅghā integration under architectural review

The deeper niche and ten-face quadrant accepted in PR #41 at `a630c53` are now repeated across all four quadrants of each elevation hypothesis. Developed shaft widths determine the accepted 55% karṇa and 35% pratiratha ornament widths. The three heights, all cardinal ornament densities and structural architecture retain their v10.5d geometry. The local Bijamaṇḍal pipal relief and fragment records establish carved vocabulary and surviving framing. Comparative morphology comes chiefly from Udayeśvara, with Un and Gondeśvara as secondary sources. Full placement, the precise recess dimensions and the ornamental profiles remain inferred. The supplied pedestal areas are model measurements. Every recess remains unfigured and the independent sculpture catalogue leaves original positions open. [Integrated renders and verification](v10.6e-integrated-jangha.md) · [Integration specification](https://github.com/novastar53/bijamandal-reconstruction/issues/42) · [Sculpture catalogue](https://github.com/novastar53/bijamandal-reconstruction/pull/44)

### v10.6e full jaṅghā architectural acceptance

Final architectural review accepted the deeper unfigured niches and the forty-face integration in PR #45, subject to bounding the karṇa crest contact. The release audit confines the pipal-tip joint to the designed crest and leaves the checked geometry byte-identical to its review exports. The 55% karṇa and 35% pratiratha waist widths, retained base, wall, tower and cardinal ornaments carry through. The architecture supplies a comparative framework for future sculpture research. The original sculptural positions and dedication remain open. [Final architectural review](https://github.com/novastar53/bijamandal-reconstruction/pull/45) · [Release verification](v10.6e-release-verification.md)

### v10.7b iconography and architectural context

The research maps the 63 wall positions in Tichit's Udayeśvara Figure 2 as comparative evidence for architectural registers and thematic pairing. At Bijamaṇḍal, the Carcikā pillar, solar evidence from the precinct and Śaiva finds retain independent evidentiary chains. Cult at the principal sanctuary and the regional location of Bhaillasvāmin remain unsettled. The eight priority fragment records include explicit gaps in measurements, original bedding and attribution. Whole figures, smaller framed compositions and multiple registers remain open hypotheses for the tall recesses. The v10.6e asset checksums and unfigured niches remain the production record. [v10.7b evidence and diagrams](research/v10.7b-iconographic-context.md) · [Research issue #47](https://github.com/novastar53/bijamandal-reconstruction/issues/47)

### v10.8d first-bhūmi roofs and summit integration under review

The reviewed canopy and two roof envelopes anchor the first-bhūmi integration. Each elevation hypothesis uses twenty principal kūṭas, sixteen embedded nandīs and the smooth local collar. The existing gavākṣa aperture widths and miniature ratha outlines are fitted to the exposed roof facets while their beds engage the roof body. The 36-rib stone crown retains the 18.157895 m crown height, 13.80 m vedī and 16 m āmalaka. Udayeśvara supplies the primary comparative architectural relationships. Un, Gondeśvara, Hardy's textual interpretation and the locally catalogued architectural fragments retain their separate evidentiary roles. The relief depths, local crest and articulated crown profiles are reconstruction choices. The open dedication hypotheses and unfigured niches carry through. [Integrated review and evidence](research/v10.8d-integrated-roofs-and-crown.md)

### v10.8d release acceptance

Architectural review accepted the matched assemblies and six numerical export audits at `7fa6e15`. The production release uses those three optimized byte streams. The first-bhūmi roofs retain the smooth collars and the approved footprint and height datums. The summit retains the articulated stone terminal and 36-rib āmalaka. Both ribbed local crests and the comparative metal terminal remain documented options. [Integration report](research/v10.8d-integrated-roofs-and-crown.md) · [Production checksum ledger](v10.8d-production-models.sha256)

### v10.9a cardinal approach selected for local study

Architectural review selected Alternative A's continuous storey and archived the independent wall pavilion. Udayeśvara informs the relationship between the framed wall niche and the larger cardinal head, with Un and Gondeśvara supplying comparative moulding and framing evidence. The measured recess and bearing in the west study describe the model. The site records do not establish those dimensions. ASI records seven excavated south steps. The west stair remains a project constraint, and the original wall passage is unresolved. A separate passage on the ASI notice proposes approaches on three sides. Their other locations and the original number of wall openings remain unresolved. Detailed west geometry remains under architectural review. [Cardinal study](research/v10.9b-devakostha.md) · [Access evidence](research/v10.9-entrance-orientation.md) · [PR #54](https://github.com/novastar53/bijamandal-reconstruction/pull/54)

### v10.9d south entrance under review

The eight moulded inner jamb feet accepted at `760f880` carry forward into the complete south doorway trial. Udayeśvara's doorway bands and stambha guide the hierarchy, with Un and Jamli supporting the comparison of frames and lintel registers. NMMA 1384727 remains a possible doorway fragment with unverified original placement and bedding. The seven excavated south steps, the inherited full model stairs and the west stair constraint retain their separate evidentiary status. The paired access plans preserve all openings while testing two interpretations of the sanctum routes. New fields remain unfigured and the inherited southern figurative overlays have a separate local archive. The geometric audit preserves the 2.600 m clear strip, the carved head near 10.278 m and the 11.305 m structural slot. [South doorway architecture, plans and verification](research/v10.9d-south-entrance.md) · [PR #54](https://github.com/novastar53/bijamandal-reconstruction/pull/54)

### v10.9e sarvatobhadra working hypothesis

The integrated study gives all four retained cardinal passages the approved v10.9d doorway and v10.9b devakoṣṭha, with equal architectural treatment by rotation. The archaeological record identifies seven excavated southern steps and leaves the original number and function of sanctum entrances unresolved. The west staircase and all inherited structural openings remain in the model. The four-entrance interpretation is an adopted reconstruction hypothesis. The earlier access comparisons remain part of the evidence record, and the figurative fields stay unfigured. [Integrated architecture and verification](research/v10.9e-sarvatobhadra-integration.md) · [Integration issue #60](https://github.com/novastar53/bijamandal-reconstruction/issues/60)

### v10.9e primary architecture accepted

The architectural review accepted the four matching cardinal entrances and devakoṣṭhas at `8a29d77`. v10.9e is the authoritative H1–H3 architecture. Its four functional entrances implement the adopted sarvatobhadra reconstruction hypothesis. The original sanctum layout remains archaeologically unresolved. The earlier orientation research, fixed site geometry, established dimensions and unfigured niches carry forward. New evidence is required to reopen a major architectural decision. [Frozen architectural baseline](research/primary-architecture-baseline.md) · [Production release and archives](v10.9e-production-release.md)

### v11.0a isolated masonry study

The v10.9e geometry is the source for the extracted jagatī and lower vedībandha faces. The Bijamaṇḍal platform photographs document visible bedding and block ends. The ASI conservation record identifies repaired platform fabric and restored southeast rathas, so specific photographed joints retain phase uncertainty. The study separates observed masonry from provisional block widths and joint dimensions. Shader grooves, shallow cuts and explicit block assemblies remain separate isolated trials. [Evidence register and masonry comparison](research/v11.0a-masonry-study.md) · [Issue #30](https://github.com/novastar53/bijamandal-reconstruction/issues/30)

The subsequent V-joint sweep uses the same course profiles and the earlier stone-block observations. The 6 mm width and 4 mm depth are provisional review settings drawn from the matched visual tests. The shader and explicit-block prototypes remain documented alternatives. No calibrated measurements establish these dimensions for the original fabric. [V-joint refinement](research/v11.0a-v-joint-refinement.md)

### v11.0b southeast base quadrant

The approved H1 base supplies the geometry for the isolated southeast review. Proposed horizontal beds and staggered head joints follow the developed plain returns while the approved moulding stations, stair junctions and architectural bearings remain fixed. The recorded ASI repairs establish modern restoration in the lower platform and southeast fabric. Block dimensions and individual joint positions are provisional. [Quadrant study and evidence](research/v11.0b-masonry-quadrant.md) · [Editable layout record](../geometry/verification/v11.0b/quadrant-layout.json)

### v11.0c complete base research

The complete-base study repeats the approved southeast joint schedule around H1–H3. The accepted 6 mm by 4 mm treatment remains provisionally dimensioned. ASI documentation identifies modern repairs at Bijamaṇḍal and replacement paving at Udayeśvara. The investigated stair treads and terrace paving retain the approved surfaces pending further evidence. The comparison plates use separate lighting normals to account for the inherited moulding tessellation. [Complete study](research/v11.0c-complete-base-masonry.md) · [Rendering diagnosis](research/v11.0c-moulding-diagnosis.md)

### v11.0e isolated tower masonry study

The two-bhūmi H1 trial treats comparative architectural registers as evidence for preserved carved units and receiving surfaces. Measured tower cuts are confined to exposed backing. The exact seam placement, dimensions and transitions are provisional. The survey sources leave concealed bedding and the original bond unresolved. [Comparative evidence and review trial](research/v11.0e-sikhara-masonry.md)

### v11.0d southeast jaṅghā masonry study

The H1 study retains the approved carved assembly groups and proposes discontinuous bed and head joints only in exposed backing, including selected ratha returns. The placement follows comparative architecture and the surviving integrity of framed Bijamaṇḍal fragments. The joint widths, depths, fades and bed datums remain reconstruction choices. The record distinguishes documented modern repairs from surviving original masonry. This study uses the adopted four-entrance hypothesis and keeps the figure fields unfigured. [Evidence, layout and verification](research/v11.0d-jangha-masonry.md)

### v11.0d complete jaṅghā masonry review

The approved southeast seam schedule is rotated to all forty decorated faces across H1–H3. The four-entrance hypothesis, historic archaeological uncertainties and original carved surfaces remain documented in the southeast study. The provisional joints are confined to plain backing and registered ratha returns. The demonstrated placement, thickness and bearing results reflect the model and the sampled sections. [Complete wall review](research/v11.0d-complete-jangha.md)

### v11.0d and v11.0e approved research milestones

Independent computation checked all six complete-wall exports and the isolated H1 tower trial. The complete wall preserved the decoded retained geometry exactly and passed the sampled rotational, bearing and clearance checks. The isolated first-bhūmi context changed corresponding backing positions by up to 0.582 µm through float32 transform baking. The archived prototypes retain the reviewed byte streams. [Independent approval records and precision finding](research/v11.0d-v11.0e-independent-approval.md)

### v11.0f complete śikhara masonry candidate

The course schedule follows exposed backing across all twenty-three bhūmis of H1–H3. The two studied levels in each tier, staggered head positions and protected carved assemblies use comparative architectural relationships. The bed positions, bond, block lengths and 6 × 4 mm joint profile remain provisional. The layout reserves the roofs, receiving seats, kūṭastambha and nandī ornament, cardinal latās, gavākṣa jāla and mahānāsīs. The consolidated study uses the approved complete-wall files, retaining the base, jaṅghā and unfigured fields. The exported backing keeps its local coordinates and placements. [Course schedule, complete comparison and verification](research/v11.0f-complete-masonry.md)
