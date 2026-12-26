import { existsSync } from 'node:fs';
import { defaultModel, revisedKCatalog } from '../viewer/model-catalog.js';

// The comparison build opens K. Exercise existing releases from their usual
// starting model and let the K suite verify the review build's own default.
export const hasK = !process.env.BIJAMANDAL_VIEWER_URL && existsSync('dist/' + revisedKCatalog[0].path);
export const productionStart = hasK ? './?model=' + defaultModel : './';
