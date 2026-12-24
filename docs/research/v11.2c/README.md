# Bijamandal v11.2c ornamental library

These three isolated studies are accepted for design review before placement. Their dimensions, relief profiles and use at Bijamandal remain conjectural. The architectural baseline is v10.9e.

| Component | Master | Comparison |
| --- | --- | --- |
| Peepal leaf after Hardy fig. 24f, with separate lower terminals | [GLB](peepal/component/pipal-24f.glb) | [Matched views](peepal/component/matched-views.png) |
| Kīrtimukha revision 22, with aligned fang and tongue tips | [GLB](kirtimukha/kirtimukha-22/mask.glb) | [Photograph and renders](kirtimukha/kirtimukha-22/full.png) |
| Horizontal vegetal scroll 01, alternating leaf-filled curls | [GLB](horizontal-scroll/creeper.glb) | [Frontal and raking light](horizontal-scroll/full.png) |

The horizontal scroll is frozen at full detail. Its 750 × 110 mm trial panel contains 1,326,880 triangles. Independent verification found a 125 mm pitch, 250 mm repeat, 6.43922 mm peak relief and identical end profiles. Preserve this master and evaluate optimized derivatives once placement is decided. [Independent measurements](horizontal-scroll/independent-verification.json)

The scroll adapts a curved border study to a horizontal band. Hardy’s fig. 33 shows the mahānāsī at Un. The lower mouldings at Mahākāleśvara I provide a separate comparison for the horizontal arrangement. [Hardy, figures 24 and 33](https://easaa.org/wp-content/uploads/2018/01/05-Hardy.pdf) · [Saurabh Saxena, Un](https://puratattva.in/un-a-paramara-temple-cosmopolis/)

## Verification

Fetch the models with Git LFS. From each component directory run `shasum -a 256 -c SHA256SUMS`. The peepal and kīrtimukha packages include prior control meshes for the generators. Use the recorded macOS environments for plate reproduction. The horizontal scroll uses the same dependencies as the kīrtimukha. Run the generators in a disposable copy to preserve the frozen masters.
