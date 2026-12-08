# Bijamaṇḍal reconstruction

A procedural, comparative reconstruction of the lost Paramāra-period shrine at Vidisha. v10.1 refines the four cardinal bhadras above the entrances of the v10.0 hypothesis. The model draws on surviving platform masonry and comparative Bhūmija architecture. See [provenance and modelling assumptions](docs/provenance.md).

![v10.0 archival preview](viewer/poster.png)

## Run the viewer

Use Node.js 22.12 or later, Python 3.12 or 3.13, and Git LFS. From the repository root:

```sh
git lfs pull
npm ci
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python geometry/bijamandal_v10_1_bhadras.py
python geometry/bijamandal_v10_2_hypotheses.py
npm run models
npm run dev
```

Open the local URL printed by Vite. The viewer starts on v10.1 and loads the compressed v10.0 comparison only when selected. Drag to orbit, right-drag or Shift-drag to pan, and scroll or pinch to zoom. The model view also supports arrow keys, plus and minus, and R to reset. Choose **Entrance** or select an annotation for a closer look. Use **Cross-section** to cut along a cardinal axis or at a height, move the cut, and reverse the retained side. The clipping plane exposes the existing geometry and leaves intersected surfaces open.

Choose H1, H2, or H3 under **v10.2 elevation hypotheses**. Turn on **Compare at same scale** to compare south-facing orthographic elevations with a shared ground line and 10 m scale bar. The [comparison plate](docs/figures/v10.2-elevations.png) shows all three alongside v10.1.

Use **Open local GLB** to open a self-contained model on your device. Bundled models include project-specific annotations and dimensions.

## Model files and web derivatives

- `viewer/models/bijamandal_v10_0_access.glb` is the archival baseline in Git LFS. Its original generator and validation data are in `geometry/`.
- `geometry/bijamandal_v10_1_bhadras.py` adds the four compositions to the archived baseline and writes the full-detail v10.1 GLB to `viewer/generated/`. It checks the exported bounds, original mesh-node roster, and location of new relief relative to the clear doorway height.
- `geometry/bijamandal_v10_2_hypotheses.py` reads that full-detail v10.1 export and generates three independent elevations. It takes optional positional arguments `H1`, `H2`, or `H3` to generate just those hypotheses. See [v10.2 provenance](docs/provenance.md#v102-bhūmija-elevation-hypotheses) and [verification files](geometry/verification/v10.2/).
- `npm run models` generates separate, simplified Meshopt GLBs in `viewer/generated/`. The viewer groups repeated geometry into GPU instances, caps device pixel ratio and redraws on demand, except during auto-rotation. Keep the full-detail models for archival inspection or editing.
- `geometry/build.py` retains the full plan-to-temple pipeline. It generates a fresh baseline and adds v10.1 in `viewer/generated/`. The pipeline also regenerates historical intermediate checks and previews in `geometry/`, so run it in a disposable copy when comparing results against the checked-in files. Satellite registration is a separate research step requiring the original private imagery.

## Static build and checks

```sh
npm run build          # App and local-file picker
npm run build:models   # App and the five generated web GLBs
npm run preview
```

Both builds write to `dist/` and work under a project subpath. To test either build, run `npx playwright install chromium` once and run `npm test` after building. The asset-free suite uses the checked-in LFS archive to test local file opening.

## GitHub Pages

The workflow is manually dispatched from the default branch. On a Pages-eligible GitHub plan, select **GitHub Actions** under **Settings → Pages**, then run **Deploy viewer to Pages**. The default publishes the app with a local-file picker. It does not include the archived model, generated models, poster, or research material.

To publish the derived GLBs publicly, first approve them for public distribution. Set the repository Actions variable `PAGES_MODEL_PUBLIC_APPROVED=true` and dispatch the workflow with **Include the approved web models and elevation hypotheses** selected. The workflow builds the web derivatives on the runner and uploads only `dist/`. GitHub Pages visibility is separate from repository visibility. [GitHub Pages publishing documentation](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site) · [GitHub Pages site visibility](https://docs.github.com/en/pages/getting-started-with-github-pages/creating-a-github-pages-site)
