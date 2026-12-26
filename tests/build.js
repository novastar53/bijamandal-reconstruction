import { existsSync } from 'node:fs';
import { defaultModel, revisedKCatalog } from '../viewer/model-catalog.js';

// The public viewer and the comparison build both open K. Exercise the
// older releases from their usual starting model.
export const live = Boolean(process.env.BIJAMANDAL_VIEWER_URL);
export const hasK = live || existsSync('dist/' + revisedKCatalog[0].path);
export const productionStart = hasK ? './?model=' + defaultModel : './';
