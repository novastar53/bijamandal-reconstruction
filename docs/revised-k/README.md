# Revised K in the reconstruction explorer

[Review notes](RELEASE-REVIEW.md) · [Model manifest](manifest.json) · [GitHub prerelease](https://github.com/novastar53/bijamandal-reconstruction/releases/tag/revised-k-portals-rc.1)

The review builds use the normal Three.js explorer. The approved catalogue, Pages workflow, rollback and release checksums stay separate. The models are conjectural studies on the revised jagatī. v10.9e remains the architectural authority.

## Run the three-model viewer

Use Node 22.12 or later, GitHub CLI and a checkout of this revision. From the repository root, run the following commands with a fresh output directory.

```sh
npm ci
gh release download revised-k-portals-rc.1 --repo novastar53/bijamandal-reconstruction --dir viewer/generated/revised-k
(cd viewer/generated/revised-k && shasum -a 256 -c SHA256SUMS)
npm run build:k
npm run preview
```

With a local copy of the integrated study, copying the reviewed H1.glb, H2.glb and H3.glb into `viewer/generated/revised-k/` also works. The build checks them against the committed manifest. Generated assets stay outside Git. Use localhost or HTTPS so Web Crypto can check the models again in the browser.

The review opens on H1. Append `?model=revised-k-h2` or `?model=revised-k-h3` to the preview URL for a particular tower. The **Open local GLB** control in this revision also recognises verified K exports by content, even if renamed.

Select **Compare at same scale** before changing the tower to hold the elevation scale. The framing allows for the full stair span. Use **South**, **East**, **North** or **West** for the four portals. **Highlight five upper stones** distinguishes the boundaries without opening artificial gaps. Hide the sill, paving, portal body and T1–T5 independently in **Architectural layers**.

![Five highlighted upper through-stones at the south entrance](through-stones.png)

## Compare with production

If the twelve approved models and the adaptive assets from the production workflow are restored locally in `viewer/generated/`, use `npm run build:k-comparison` followed by `npm run preview`. The picker includes the three K studies followed by RC1, v11.0f, v10.9e and v10.8d. Switching to K clears any older distance geometry. K has one full-detail representation per hypothesis.

## Check the outputs

After either review build run `npm test -- tests/revised-k.spec.js` with Playwright Chromium installed, or set `BIJAMANDAL_CHROMIUM` to a local Chrome executable. The tests exercise the compiled viewer under the repository subpath. They check the three GLBs, all twelve entrance groups, marker and layer controls, the complete stair span, sections, fixed scale, material notes, local GLB recognition and a corrupted download. The comparison build also exercises the transition from an active RC1 distance proxy to full-detail K.

The ordinary `npm run build` and production `npm run build -- --mode reconstruction-lod` commands retain their existing asset sets. Run the production tests on the latter build. No Pages workflow dispatch is needed for review.
