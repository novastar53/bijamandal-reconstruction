# Revised K in the reconstruction explorer

[Review notes](RELEASE-REVIEW.md) · [Model manifest](manifest.json) · [GitHub prerelease](https://github.com/novastar53/bijamandal-reconstruction/releases/tag/revised-k-portals-rc.1)

The [public viewer](https://blog.vikrampawar.com/bijamandal-reconstruction/) retains revised K [H1](https://blog.vikrampawar.com/bijamandal-reconstruction/?model=revised-k-h1). [H2](https://blog.vikrampawar.com/bijamandal-reconstruction/?model=revised-k-h2) and [H3](https://blog.vikrampawar.com/bijamandal-reconstruction/?model=revised-k-h3) retain the same four portals. All three are conjectural. v10.9e remains the architectural authority. The prerelease notes record the state before deployment.

## Jagatī key

Switch on **Jagatī labels** in any revised K view. Choose an entrance and a detail, then orbit or zoom. **Refit** restores that detail. Switch the labels off to keep the camera position, or use **Reset** to see the whole model. Labels follow their architectural layers and disappear behind the masonry.

[Stair approach](https://blog.vikrampawar.com/bijamandal-reconstruction/?model=revised-k-h1&jagati=stair) · [Platform corner](https://blog.vikrampawar.com/bijamandal-reconstruction/?model=revised-k-h1&jagati=platform) · [Upper courses](https://blog.vikrampawar.com/bijamandal-reconstruction/?model=revised-k-h1&jagati=terrace) · [Flank and return](https://blog.vikrampawar.com/bijamandal-reconstruction/?model=revised-k-h1&jagati=flank) · [Lower terrace](https://blog.vikrampawar.com/bijamandal-reconstruction/?model=revised-k-h1&jagati=wall)

**Key** opens the related sheet. **Browse jagatī key** opens the full seven-sheet reference from the sidebar. The drawings include later 24R and 24S studies. The pins identify corresponding surfaces present on revised K. The T01–T11 codes identify terrace courses and T1–T5 identify portal through-stones.

## Run the three-model viewer

These historical instructions apply to commit `94be63d`. For the current six-model build see [Revised K2](../revised-k2/).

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

## Pages and rollback

See [Revised K2](../revised-k2/) for current publication and rollback instructions. The following describes the earlier deployment.

The Pages workflow at 94be63d requires `include_models=true` to publish a model bundle. With both rollback options off it downloads the three GLBs named in the release manifest and builds `revised-k-comparison`. Vite checks their hashes before bundling. `node scripts/model-archive.mjs verify-pages dist` checks all fifteen compiled files against the RC1 ledger and the separate K manifest. The workflow verifies the adaptive detail assets separately. K uses the original full geometry at all distances.

To restore RC1, dispatch **Deploy viewer to Pages** on main with `include_models=true`, `rollback_rc1=true`, `rollback_v110f=false` and no archive run override. This checks out [22588ad](https://github.com/novastar53/bijamandal-reconstruction/commit/22588ad9d8dc6f01e76b7397d74ea8d9c6579ed3) from [the prior successful deployment](https://github.com/novastar53/bijamandal-reconstruction/actions/runs/50548181480). The workflow restores the twelve-model bundle with the corrected basalt attribution and its adaptive detail checks. The separate v11.0f rollback remains available. Restore K by dispatching the model build with both rollback switches off.

After deploying K, run the live checks from this checkout with a trailing slash in the URL.

```sh
BIJAMANDAL_VIEWER_URL=https://blog.vikrampawar.com/bijamandal-reconstruction/ npm test -- tests/revised-k.spec.js
```

These checks download and decode H1–H3, validate all twelve portal assemblies and exercise each entrance in the browser. After an RC1 rollback, run `tests/v10.9e-review.spec.js` from the pinned RC1 checkout instead.
