# Bijamaṇḍal reconstruction

A procedural, comparative reconstruction of the lost Paramāra-period shrine at Vidisha. [v11.0f](docs/v11.0f-release.md) completes masonry on the authoritative v10.9e architecture. v10.6e incorporated the approved jaṅghā on all forty decorated faces of each elevation hypothesis. It retains the carved mahānāsīs and continuous gavākṣa jāla. The model draws on surviving platform masonry and comparative Bhūmija architecture. See [provenance and modelling assumptions](docs/provenance.md).

![v10.0 archival preview](viewer/poster.png)

## Revised K2

[Open the viewer](https://blog.vikrampawar.com/bijamandal-reconstruction/) · [H1](https://blog.vikrampawar.com/bijamandal-reconstruction/?model=revised-k2-h1) · [H2](https://blog.vikrampawar.com/bijamandal-reconstruction/?model=revised-k2-h2) · [H3](https://blog.vikrampawar.com/bijamandal-reconstruction/?model=revised-k2-h3) · [Model notes and verification](docs/revised-k2/)

The viewer opens on Revised K2 H1. All three hypotheses use the 24Y platform, with a conjectural 4.10 m pīṭha and paving at +6.10 m.

## Revised K

[Open the previous H1](https://blog.vikrampawar.com/bijamandal-reconstruction/?model=revised-k-h1) or [review the earlier models](docs/revised-k/). H2 and H3 share its revised jagatī, four entrances and five-block upper course. These reconstructions are conjectural. v10.9e remains the architectural authority.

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
python geometry/bijamandal_v10_3_integration.py
npm run models
python geometry/bijamandal_v10_4c_integration.py web
node scripts/prepare-lata-integration.mjs
npm run dev
```

Open the local URL printed by Vite. The viewer starts on v11.0f H1 and loads other versions when selected. Drag to orbit, right-drag or Shift-drag to pan, and scroll or pinch to zoom. The model view also supports arrow keys, plus and minus, and R to reset. Choose **Entrance** or select an annotation for a closer look. Use **Cross-section** to cut along a cardinal axis or at a height, move the cut, and reverse the retained side. The clipping plane exposes the existing geometry and leaves intersected surfaces open.

Choose H1, H2, or H3 for v11.0f, v10.9e or v10.8d. Use **Archived models** to download an earlier release and inspect it with **Open local GLB**. Turn on **Compare at same scale** to compare south-facing orthographic elevations with a shared ground line and 10 m scale bar. Use **Jaṅghā detail** to see the structural wall separately from its niche and pilaster trim. Use **Mahānāsī** and **Gavākṣa jāla** to inspect the superstructure carvings independently. The latā spine, rails and receiving seats have a separate control.

Use **Open local GLB** to open a self-contained model on your device. Bundled models include project-specific annotations and dimensions.

## Model files and web derivatives

- `viewer/models/bijamandal_v10_0_access.glb` is the archival baseline in Git LFS. Its original generator and validation data are in `geometry/`.
- `geometry/bijamandal_v10_1_bhadras.py` adds the four compositions to the archived baseline and writes the full-detail v10.1 GLB to `viewer/generated/`. It checks the exported bounds, original mesh-node roster, and location of new relief relative to the clear doorway height.
- `geometry/bijamandal_v10_2_hypotheses.py` reads that full-detail v10.1 export and generates three independent elevations. It takes optional positional arguments `H1`, `H2`, or `H3` to generate just those hypotheses. See [v10.2 provenance](docs/provenance.md#v102-bhūmija-elevation-hypotheses) and [verification files](geometry/verification/v10.2/).
- `geometry/bijamandal_v10_3_integration.py` builds three new GLBs from the archived v10.2 elevations and replaces the upper kūṭastambha chains with the reviewed v10.3b components. It accepts optional arguments `H1`, `H2` or `H3`. See the [integration checks](geometry/verification/v10.3/).
- `geometry/bijamandal_v10_4c_integration.py web` generates the three accepted ornament meshes. `node scripts/prepare-lata-integration.mjs` instances them in the v10.3 web scenes, verifies retained mesh data and writes the v10.4c web models. See the [four-face verification](geometry/verification/v10.4c-integration/).
- `npm run models` generates the earlier, simplified Meshopt GLBs in `viewer/generated/`. The viewer groups repeated geometry into GPU instances, caps device pixel ratio and redraws on demand, except during auto-rotation. Keep the full-detail models for archival inspection or editing.
- `geometry/bijamandal_v10_5d_integration.py components` builds the accepted carving and the two local aperture archives. `node scripts/prepare-mahanasi-integration.mjs --no-audit-copy` produces the three v10.5d web models from the v10.4c web exports.
- `geometry/build.py` retains the full plan-to-temple pipeline. It generates a fresh baseline and adds v10.1 in `viewer/generated/`. The pipeline also regenerates historical intermediate checks and previews in `geometry/`, so run it in a disposable copy when comparing results against the checked-in files. Satellite registration is a separate research step requiring the original private imagery.

## Offline visualization

Blender Cycles renders offline presentation stills and animation from approved full-detail exports. The Python generators define the architecture, and Three.js serves the interactive models. [Reproducible H1 comparison and render setup](docs/research/blender-cycles-v10.8d.md) · [v12.0 presentation plan](docs/research/v12.0-presentation-plan.md)

## Static build and checks

```sh
npm run build          # App and local-file picker
npm run build:models   # App and the twelve pre-K web GLBs
npm run preview
```

Both builds write to `dist/` and work under a project subpath. To test either build, run `npx playwright install chromium` once and run `npm test` after building. The asset-free suite uses the checked-in LFS archive to test local file opening.

## GitHub Pages

See the [v10.6e release verification](docs/v10.6e-release-verification.md) and the [integrated assembly checks](docs/v10.6e-integrated-jangha.md).

The workflow is manually dispatched from the default branch. On a Pages-eligible GitHub plan, select **GitHub Actions** under **Settings → Pages**, then run **Deploy viewer to Pages**. The default publishes the app with a local-file picker. It does not include the archived model, generated models, poster, or research material.

Publishing the derived GLBs requires `PAGES_MODEL_PUBLIC_APPROVED=true` and the Pages **Include the approved web models and elevation hypotheses** option. Pages verifies the permanent archives, twelve existing GLBs, three revised K GLBs and adaptive assets before deployment. [Current deployment and rollback](docs/revised-k/#pages-and-rollback). Use the retention guide for the local build, archive workflow and rollback procedure. [Model retention and restoration](docs/model-retention.md) · [Archive manifest](viewer/model-archive.json) · [GitHub Pages publishing documentation](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)
