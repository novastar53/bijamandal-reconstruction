# Public model retention and restoration

The proposed Pages bundle contains v10.4c, v10.5d and v10.6e H1–H3. It opens on v10.6e H1. v10.0, v10.1, v10.2 H1–H3 and v10.3 H1–H3 have permanent, individually downloadable Release assets. The viewer's **Archived models** section links to them and to their source records. [Machine-readable manifest](../viewer/model-archive.json) · [Original production checksums](v10.6e-production-models.sha256)

| Archive | Pinned reconstruction source | Provenance, comparison renders and checks |
| --- | --- | --- |
| [v10.0](https://github.com/novastar53/bijamandal-reconstruction/releases/tag/archive-v10.0) | `a3e3767b5610adb525d3928dc660f5a2ab03dcb1` | Original provenance, numerical verification and archival preview. The distinct full-detail v10.0 source also remains in Git LFS. |
| [v10.1](https://github.com/novastar53/bijamandal-reconstruction/releases/tag/archive-v10.1) | `bc86c8eecca69bae04fb48b4985b9d45439494f7` | Cardinal-bhadra provenance and embedded export checks. The matched south elevation is preserved with v10.2. |
| [v10.2](https://github.com/novastar53/bijamandal-reconstruction/releases/tag/archive-v10.2) | `2249e7ee447b5a1d09d0377f57f2fda4ea3f4520` | H1–H3 verification and the [same-scale comparison with v10.1](figures/v10.2-elevations.png). |
| [v10.3](https://github.com/novastar53/bijamandal-reconstruction/releases/tag/archive-v10.3) | `e6e92a4da879a0100d678afe6f25fff99616b52d` | Isolated and junction studies, integrated verification and [matched orthographic elevations](figures/v10.3-full-elevations.png). |

The four archive tags were created at the historical source commits. The optimized files were copied from the approved production byte streams. Each Release links to its historical records and includes a per-version JSON manifest. GitHub Releases have no Actions artifact expiry. The Pages preflight checks each retained production checksum ledger against the combined active and archived catalogues. It also checks the historical approval record, source tag, asset state, size and SHA-256. After building, Pages verifies the exact file set and every checksum in `dist/generated/`. [Existing 17-model rollback archive](https://github.com/novastar53/bijamandal-reconstruction/releases/tag/v10.6e) · [GitHub Releases documentation](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases)

## Release immutability and independent backup

GitHub's repository-wide **Enable release immutability** setting currently reports disabled. Enabling it applies to future publications and locks the release assets and tag. The existing upload-to-draft workflow is compatible because it verifies the attachments before publishing. Existing archives remain mutable under that setting. Keep a checksum-verified copy of the archive GLBs and manifest on storage independent of GitHub and the worktree. [GitHub release immutability settings](https://docs.github.com/en/code-security/how-tos/secure-your-supply-chain/establish-provenance-and-integrity/prevent-release-changes) · [Release attestations](https://docs.github.com/en/code-security/concepts/supply-chain-security/immutable-releases)

## Restore a model

To inspect one archived model, expand **Archived models**, follow its GLB link and choose **Open local GLB**. The file remains on the device. For a checksum-verified download from the command line, use Node 22.12 or newer. Omit model IDs to verify and restore all archived GLBs.

```sh
node scripts/model-archive.mjs restore ./restored-models v10.0 v10.3-h3
```

The command verifies every new download before placing it in the destination. It reuses a matching file and stops on a mismatched existing file without overwriting it. For a version-aware viewer with the older models restored to the selector, first supply the active GLBs as described below, then run the review build.

```sh
node scripts/model-archive.mjs restore viewer/generated
npm run build:review
```

## Rehearse or roll back a deployment

The v10.6e Release tar preserves all seventeen original GLBs, including the nine active models. Verify the versioned Releases and extract the active paths for a local Pages rehearsal. The tar's SHA-256, as published by GitHub, is `c836d6376a200d8ad62db09aea069db4b8bc11a909306b14371f8bc9ea855749`.

```bash
staging=$(mktemp -d)
gh release download v10.6e --pattern pages-models-v10.6e.tar --dir "$staging"
node scripts/model-archive.mjs verify
node scripts/model-archive.mjs active-checksums > "$staging/checksums"
members=()
while read -r digest path; do
  members+=("./$path")
done < "$staging/checksums"
tar -xf "$staging/pages-models-v10.6e.tar" -C viewer -- "${members[@]}"
(cd viewer && shasum -a 256 -c "$staging/checksums")
npm ci
npm run build:models
node scripts/model-archive.mjs verify-dist dist
```

If the public selector needs to return to seventeen models, revert the retention change on `main` in a reviewed PR and dispatch Pages with model publishing enabled. The previous workflow restores all seventeen from the intact v10.6e Release tar and checks their SHA-256 values. Leave the four versioned Releases in place. An architecture checkout is unnecessary for restoring the original optimized bytes.

## Future releases

1. Register the newly approved architectural release at the top of the catalogue. The latest three entries populate the active selector, with the newest H1 as default. Pin the approved checksum list and the permanent source tar in the Pages workflow for each promotion. Keep the earlier lists and tars. Register each new production checksum list in the [required ledger inventory](model-approval-ledgers.json).
2. Add the retiring release's version, hypotheses, dimensions, original byte lengths and SHA-256 values, source commit, tag, and research paths to the archive manifest. Record the full Git commit and path of the historical checksum manifest in `approvedChecksums`. Publication and Pages verification compare the retiring bytes with that pinned manifest even after the active checksum list changes. Keep the retiring GLBs in the durable rollback tar until the new releases have been verified.
3. With `PAGES_MODEL_PUBLIC_APPROVED=true`, dispatch **Publish approved model archives** from `main` with the permanent Release tag containing the retiring bytes. It discovers all missing archives from the manifest, checks the supplied bytes, uploads to draft Releases, and publishes only after checking the file sizes and digests. The workflow downloads and verifies fresh copies of the newly published GLBs. Already published archives are verified and reused. It does not deploy anything.
4. Check the workflow's verified-restoration result. Review the smaller candidate bundle and run the viewer regression tests. Only then dispatch Pages with models enabled. The gate and the archive preflight must pass before Pages can publish the smaller bundle.

## Verification for this draft

- All eight GLBs downloaded from their versioned Releases into an empty directory and matched the original sizes and SHA-256 checksums. A selective restore, repeat publish and corrupt-file rejection also passed.
- The review build contained all seventeen original GLBs. Chrome loaded each of the eight restored archives in same-scale mode and reported its recorded height. The local-file build opened a restored GLB without an outbound request.
- All nine applicable Chrome tests passed against the candidate. These covered all nine active selections, the keyboard-accessible archive, material presets, section controls and independent architectural layers. The software-rendered attempt timed out on a PBR canvas capture. The hardware-rendered run passed the capture and the other applicable checks.
- The Pages deployment workflow was left idle during review. The active candidate was built locally from the permanent rollback tar using the same paths and checksums as Pages.

## Storage audit

Sizes are logical asset bytes, except the GitHub repository summary, which the API reports in KiB. The Pages bundle comparison uses the existing release build and the local candidate build. The live site still serves the seventeen-model bundle while the PR is under review. The Release totals count downloadable assets and omit GitHub-generated Git source snapshots.

| Measure | Before archiving | After archiving or staged build |
| --- | ---: | ---: |
| GitHub repository summary | 29,360 KiB | 29,360 KiB reported after the draft was opened. The draft adds ordinary code and documentation. |
| Git LFS pointers reachable in this repository | 5 objects, 127,757,328 bytes | Same five objects and byte counts |
| GLBs in Pages | 17, 394,595,268 bytes | 9, 259,297,540 bytes in the candidate |
| Total built Pages payload | 400,861,886 bytes | About 265.6 MB in the candidate |
| Permanent Release assets | 394,644,480 bytes | 529,946,551 bytes |
| Duplicate local GLBs, excluding symlinks and identical inodes | 24 SHA-256 groups, 28 surplus files, 451,481,840 bytes | 24 groups, 54 surplus files, 1,105,374,648 bytes while rehearsing. The additional 26 files are the nine staged active GLBs, nine candidate build outputs, and eight restored archive files. |

The inventory covered the primary checkout's `viewer/generated/`, the v10.6e worktree's `viewer/generated/` and `dist/`, and the approved-model staging directory. The two generated directories contained 136 regular GLBs (3,124,596,896 bytes) and 12 regular GLBs (893,669,056 bytes) respectively. GitHub's LFS billing and transfer totals were outside this audit. The five tracked LFS pointers were inventoried by their declared object size.

Old derived `dist/` copies, verified copies of approved GLBs in ignored staging directories, and re-creatable browser output are candidates for cleanup after review. Keep the full-detail model exports, component alternatives and all other unique geometry until separately reviewed. This change did not remove existing downloads, change Git history, prune LFS, or delete the pre-existing local assets.
