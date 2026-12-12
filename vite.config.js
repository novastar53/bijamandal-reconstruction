import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vite';
import { activeModelCatalog, archivedModelCatalog, v108dReviewCatalog } from './viewer/model-catalog.js';

export default defineConfig(({ command, mode }) => {
  const archiveReview = mode === 'review';
  const roofCrownReview = mode === 'v10.8d-review';
  const includeModels = mode === 'reconstruction' || archiveReview || roofCrownReview;
  const modelCatalog = archiveReview ? [...activeModelCatalog, ...archivedModelCatalog] :
    roofCrownReview ? [...v108dReviewCatalog, ...activeModelCatalog] : activeModelCatalog;
  return {
    root: fileURLToPath(new URL('./viewer/', import.meta.url)),
    base: './',
    publicDir: false,
    define: {
      __MODEL_BUNDLE__: command === 'serve' || includeModels,
      __ARCHIVE_REVIEW__: archiveReview,
      __V108D_REVIEW__: roofCrownReview,
    },
    build: {
      outDir: fileURLToPath(new URL('./dist/', import.meta.url)),
      emptyOutDir: true,
    },
    plugins: [{
      name: 'bijamandal-models',
      async generateBundle() {
        const manifest = await readFile(new URL('./viewer/model-archive.json', import.meta.url));
        this.emitFile({ type: 'asset', fileName: 'model-archive.json', source: manifest });
        if (!includeModels) return;
        for (const { id } of modelCatalog) {
          const fileName = `generated/${id}.glb`;
          const source = await readFile(new URL(`./viewer/${fileName}`, import.meta.url));
          if (source.toString('ascii', 0, 4) !== 'glTF') {
            throw new Error(`Invalid GLB at ${fileName}. Prepare the GLBs before building the viewer.`);
          }
          this.emitFile({ type: 'asset', fileName, source });
        }
      },
    }],
  };
});
