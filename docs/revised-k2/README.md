# Revised K2 web release

[Model notes](RELEASE.md) · [Identity and dimensions](manifest.json) · [Geometry checks](checks.json) · [Prior release](../revised-k/)

[H1](https://blog.vikrampawar.com/bijamandal-reconstruction/?model=revised-k2-h1) · [H2](https://blog.vikrampawar.com/bijamandal-reconstruction/?model=revised-k2-h2) · [H3](https://blog.vikrampawar.com/bijamandal-reconstruction/?model=revised-k2-h3) · [Download the release](https://github.com/novastar53/bijamandal-reconstruction/releases/tag/revised-k2)

The viewer opens on K2 H1. The selector keeps H2, H3, Revised K and the twelve earlier production models available. To compare against K, enable the fixed-scale elevation control and select the matching hypothesis. The jagatī key includes earlier studies. For K2 course dimensions use the measured section accompanying the review.

## Reproduce the web models

Use a clean checkout with Node 24, npm ci, a C++17 compiler and Python with NumPy. Set STUDY to the directory containing K-S2-south24Y and K-Revised-K2. The inputs are output/Jagati-24Y.glb in the first study and output/audit.json plus models/Revised-K2-H1.glb through H3 in the second. Use an empty scratch directory and allow several GB for intermediate geometry. Run the generators only when rebuilding the release, as they write new manifests and models.

```sh
mkdir tmp-k2
mkdir -p viewer/generated/revised-k2
node scripts/k2-platform.mjs "$STUDY" tmp-k2
node scripts/k2-pack.mjs "$STUDY" tmp-k2
node scripts/k2-verify.mjs "$STUDY" tmp-k2
c++ -std=c++17 -O3 scripts/k2-surface.cpp -o tmp-k2/measure
tmp-k2/measure <tmp-k2/surface.bin >tmp-k2/metrics.bin 2>tmp-k2/measure.log
python3 scripts/k2-stats.py tmp-k2
git diff -- docs/revised-k2
```

For an existing package, check SHA256SUMS with `shasum -a 256 -c SHA256SUMS` in the package directory. Place the three web-k2 GLBs in viewer/generated/revised-k2 and the three revised-k-portals-rc.1 GLBs in viewer/generated/revised-k. Use `npm run build:k` for the six K and K2 choices. For the full build restore the prior production files and adaptive reliefs as in .github/workflows/pages.yml, then run the following with Chromium available to Playwright.

```sh
npm run build:k-comparison
node scripts/model-archive.mjs verify-pages dist
node scripts/verify-adaptive-lod-assets.mjs dist/adaptive-lod
npm test -- k2.spec.js revised-k.spec.js jagati.spec.js v10.9e-review.spec.js
npm run preview -- --host 127.0.0.1
```

## Publication and rollback

After approval, publish the reviewed viewer revision and attach the three individual web GLBs and verification files to the release named by the manifest (revised-k2). The workflow reads GLBs directly from the release. Keep the original K2 masters in the study archive. Verify the uploaded checksums before dispatching Pages. The repository variable PAGES_MODEL_PUBLIC_APPROVED must be true. Select include_models and leave all rollback switches off. Check the default H1 view, H2 and H3, labels, entrances and previous K links on the deployed site.

To restore Revised K and its jagatī labels, dispatch Pages with include_models and rollback_k enabled and both other rollback switches off. This builds commit 94be63de4464cae8111310724b9262029fee3330 with the previous release assets. Keep those assets available.
