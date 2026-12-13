import { createHash } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vite';
import { activeModelCatalog, archivedModelCatalog } from './viewer/model-catalog.js';

export default defineConfig(({ command, mode }) => {
  const archiveReview = mode === 'review';
  const lodReview = mode === 'lod-review';
  const includeModels = mode === 'reconstruction' || archiveReview || lodReview;
  const modelCatalog = archiveReview ? [...activeModelCatalog, ...archivedModelCatalog] : activeModelCatalog;
  return {
    root: fileURLToPath(new URL('./viewer/', import.meta.url)),
    base: './',
    publicDir: false,
    define: {
      __MODEL_BUNDLE__: command === 'serve' || includeModels,
      __ARCHIVE_REVIEW__: archiveReview,
      __LOD_REVIEW__: lodReview,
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
        if (lodReview) {
          const catalogue = JSON.parse(await readFile(new URL('./viewer/adaptive-lod-catalogue.json', import.meta.url)));
          for (const [id, spec] of Object.entries(catalogue)) {
            for (const [type, digest] of [['json',spec.manifestSHA256],['glb',spec.packSHA256]]) {
              const fileName = 'generated/adaptive-lod/' + id + '.' + type;
              const source = await readFile(new URL('./viewer/' + fileName,import.meta.url));
              if (createHash('sha256').update(source).digest('hex') !== digest) {
                throw new Error('Adaptive LOD review asset checksum mismatch for ' + id);
              }
              this.emitFile({type:'asset',fileName,source});
            }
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
