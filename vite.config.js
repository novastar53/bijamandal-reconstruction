import { createHash } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vite';
import { verifiedLODAssets } from './scripts/verify-adaptive-lod-assets.mjs';
import { catalogFor } from './viewer/model-catalog.js';

export default defineConfig(({ command, mode }) => {
  const adaptiveLOD = ['lod-review', 'reconstruction-lod', 'revised-k-comparison'].includes(mode);
  const includeModels = ['reconstruction', 'review', 'revised-k'].includes(mode) || adaptiveLOD;
  const modelCatalog = catalogFor(mode);
  return {
    root: fileURLToPath(new URL('./viewer/', import.meta.url)),
    base: './',
    publicDir: false,
    define: {
      __MODEL_BUNDLE__: command === 'serve' || includeModels,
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
        for (const { id, path, sha256 } of modelCatalog) {
          const fileName = path ?? `generated/${id}.glb`;
          const source = await readFile(new URL(`./viewer/${fileName}`, import.meta.url));
          if (sha256 && createHash('sha256').update(source).digest('hex') !== sha256) {
            throw new Error(`Review model checksum mismatch at ${fileName}.`);
          }
          if (source.toString('ascii', 0, 4) !== 'glTF') {
            throw new Error(`Invalid GLB at ${fileName}. Prepare the GLBs before building the viewer.`);
          }
          this.emitFile({ type: 'asset', fileName, source });
        }
      },
    }],
  };
});
