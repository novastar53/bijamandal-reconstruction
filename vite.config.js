import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vite';
import { verifiedLODAssets } from './scripts/verify-adaptive-lod-assets.mjs';
import { activeModelCatalog, archivedModelCatalog } from './viewer/model-catalog.js';

export default defineConfig(({ command, mode }) => {
  const archiveReview = mode === 'review';
  const adaptiveLOD = mode === 'lod-review' || mode === 'reconstruction-lod';
  const includeModels = mode === 'reconstruction' || archiveReview || adaptiveLOD;
  const modelCatalog = archiveReview ? [...activeModelCatalog, ...archivedModelCatalog] : activeModelCatalog;
  return {
    root: fileURLToPath(new URL('./viewer/', import.meta.url)),
    base: './',
    publicDir: false,
    define: {
      __MODEL_BUNDLE__: command === 'serve' || includeModels,
      __ARCHIVE_REVIEW__: archiveReview,
      __ADAPTIVE_LOD__: adaptiveLOD,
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
        if (adaptiveLOD) {
          const directory=fileURLToPath(new URL('./viewer/generated/adaptive-lod/',import.meta.url));
          for (const [file,source] of await verifiedLODAssets(directory)) {
            this.emitFile({type:'asset',fileName:'adaptive-lod/'+file,source});
          }
        }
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
