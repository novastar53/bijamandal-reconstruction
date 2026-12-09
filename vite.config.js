import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vite';
import { modelCatalog, reviewModels } from './viewer/model-catalog.js';

export default defineConfig(({ command, mode }) => {
  const review = mode === 'review';
  const includeModels = mode === 'reconstruction' || review;
  return {
    root: fileURLToPath(new URL('./viewer/', import.meta.url)),
    base: './',
    publicDir: false,
    define: {
      __MODEL_BUNDLE__: command === 'serve' || includeModels,
      __MAHANASI_REVIEW__: review,
    },
    build: {
      outDir: fileURLToPath(new URL('./dist/', import.meta.url)),
      emptyOutDir: true,
    },
    plugins: includeModels ? [{
      name: 'bijamandal-models',
      async generateBundle() {
        const models = review ? [...modelCatalog, ...reviewModels] : modelCatalog;
        for (const { id } of models) {
          const fileName = `generated/${id}.glb`;
          const source = await readFile(new URL(`./viewer/${fileName}`, import.meta.url));
          if (source.toString('ascii', 0, 4) !== 'glTF') {
            throw new Error(`Invalid GLB at ${fileName}. Prepare the GLBs before building the viewer.`);
          }
          this.emitFile({ type: 'asset', fileName, source });
        }
      },
    }] : [],
  };
});
