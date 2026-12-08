# Bijamaṇḍal reconstruction

A procedural, comparative reconstruction of the lost Paramāra-period shrine at Vidisha. The current hypothesis (v10.0) combines a Śataśṛṅga-inspired ground plan, seven Bhūmija tiers, cardinal relief, a reference-derived crown and lowered cardinal entrances. This is not a measured reconstruction of the original superstructure.

![Reconstruction preview](viewer/poster.png)

## Run the interactive viewer

From the repository root:

```sh
python3 -m http.server 8000 --directory viewer
```

Open http://localhost:8000 in a WebGL2-capable browser. The full project download includes `viewer/models/bijamandal_v10_0_access.glb`; if cloning only the Git repository, copy the separately distributed GLB to that location, or use **Open GLB** to select a local file. No npm installation, internet connection or external CDN is needed. A modern GPU is recommended for this high-detail model.

Controls: drag to orbit; right-drag or Shift-drag to pan; scroll/pinch to zoom. Perspective, cardinal front, side, top, entrance, reset and fullscreen presets are provided. Toggle architectural layers, orthographic projection, material or auto-rotation. Local model files are not uploaded. Layer grouping is inferred from mesh names. This is a project-specific GLB viewer, not a general-purpose glTF renderer: it supports the uncompressed, non-interleaved triangle geometry and vertex colours used by the reconstruction, not textures, animation or compressed GLB extensions. The static historical metrics refer to v10.0 even when another model is opened.

## Repository layout

- `geometry/`: original procedural Python generators and current geometry inputs, including four seed component GLBs. `archive/` retains earlier Python experiments; not all historical inputs are bundled and they are not part of the active build.
- `geometry/build.py`: orchestration of the canonical plan → base → wall → first bhūmi → seven tiers → cardinal relief → crown → entrance pipeline. The canonical plan JSON is a checked-in input.
- `viewer/`: dependency-free WebGL2 viewer; model binaries are kept outside Git history.
- `docs/`: methodology, provenance and uncertainty notes.
- `tests/`: Node smoke test for parsing, camera maths and renderer dispatch using mocked graphics calls; not a visual GPU test.

## Regenerate the model

Use Python 3.12 or 3.13 and a clean virtual environment. The pinned versions are the versions present in the development environment; installation on other systems has not been verified.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python geometry/build.py
```

The full pipeline may consume substantial RAM and disk. The final generator writes geometry and validation data and copies the final model into the viewer. The original individual stage scripts also contain preview functions with historical Linux font paths. The orchestration skips the main preview rendering calls. The full clean rebuild has not been run after packaging. Satellite registration is an archived research step and requires the original private imagery, which is not distributed here.

## Validation

```sh
node --check viewer/viewer.js
node tests/viewer-smoke.cjs
```

The packaged model is the original v10.0 export, not a new reconstruction. The GLB is 109,034,280 bytes, exceeding GitHub's ordinary Git file limit. Use a separately hosted release asset, Git LFS (after installing and configuring it), or a local model file. The included `.gitignore` intentionally excludes generated full-size models. The viewer bundle already includes the model for offline use.

## GitHub

The downloadable project includes a local Git repository with an initial commit. To publish it privately, install GitHub CLI, authenticate, then run:

```sh
gh auth login
gh repo create bijamandal-reconstruction --private --source=. --remote=origin --push
```

Only the tracked source, small seed assets and documentation are pushed. The full model can be uploaded separately as a release asset:

```sh
gh release create v10.0 viewer/models/bijamandal_v10_0_access.glb --title 'Bijamandal v10.0' --notes 'Comparative architectural reconstruction; not a surveyed original.'
```

No remote repository or release was created in this session. No scholarly PDFs or user-supplied satellite photographs are included. See `docs/provenance.md` for the evidence hierarchy and limitations.
