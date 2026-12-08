import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vite';
import { lataReviewModels, modelCatalog } from './viewer/model-catalog.js';

export default defineConfig(({ command, mode }) => {
  const review = mode === 'reconstruction-review';
  const includeModels = mode === 'reconstruction' || review;
  const bundledModels = review ? [...modelCatalog, ...lataReviewModels] : modelCatalog;
  return {
    root: fileURLToPath(new URL('./viewer/', import.meta.url)),
    base: './',
    publicDir: false,
    define: {
      __LATA_REVIEW__: review,
      __MODEL_BUNDLE__: command === 'serve' || includeModels,
    },
    build: {
      outDir: fileURLToPath(new URL('./dist/', import.meta.url)),
      emptyOutDir: true,
    },
    plugins: includeModels ? [{
      name: 'bijamandal-models',
      async generateBundle() {
        for (const { id } of bundledModels) {
          const fileName = `generated/${id}.glb`;
          const source = await readFile(new URL(`./viewer/${fileName}`, import.meta.url));
          if (source.toString('ascii', 0, 4) !== 'glTF') {
            throw new Error(`Invalid GLB at ${fileName}. Run npm run models first.`);
          }
          this.emitFile({ type: 'asset', fileName, source });
        }
      },
    }] : [],
  };
});
