import study from '../geometry/bijamandal_v10_2_hypotheses.json' with { type: 'json' };
import k2 from '../docs/revised-k2/manifest.json' with { type: 'json' };
import revisedK from '../docs/revised-k/manifest.json' with { type: 'json' };
import archive from './model-archive.json' with { type: 'json' };

// Add each approved architectural release at the top. The older releases stay
// registered so the review build can restore and compare them at the same scale.
const releases = [
  ['v11.0f', 'approved masonry on v10.9e architecture'],
  ['v10.9e', 'sarvatobhadra reconstruction hypothesis'],
  ['v10.8d', 'first-bhūmi roofs and summit crown'],
  ['v10.6e', 'integrated jaṅghā'],
  ['v10.5d', 'cardinal mahānāsīs'],
  ['v10.4c', 'cardinal latās'],
  ['v10.3', 'refined kūṭastambhas'],
  ['v10.2', 'elevation hypotheses'],
];

function releaseModels([version, description]) {
  return study.hypotheses.map((model) => ({
    ...model,
    id: model.id.replace('v10.2', version),
    group: version + ' ' + description,
  }));
}

export const activeModelCatalog = releaseModels(['v11.1c-rc.1','conjectural centred carving on v10.9e architecture']).concat(releases.slice(0, 3).flatMap(releaseModels));
export const hypotheses = releases.filter(([version]) => ['v10.2', 'v10.3'].includes(version)).flatMap(releaseModels);
export const archivedModelCatalog = [
  ...releases.slice(3).flatMap(releaseModels),
  { id: 'v10.1', label: 'v10.1 baseline', bhumis: 7, targetHeightM: 82.49 },
  { id: 'v10.0', label: 'v10.0 baseline', bhumis: 7, targetHeightM: 82.49 },
];
export const archiveReleases = archive.releases.toReversed();
export const approvedChecksums = '../docs/v11.1c-rc.1-production-models.sha256';
export const defaultModel = activeModelCatalog[0].id;

// Pages adds K separately so the twelve RC1-era model hashes remain independently verifiable.
export const revisedKCatalog = revisedK.models.map(model => ({
  ...model,
  group: 'Revised K · conjectural portals',
  path: 'generated/revised-k/' + model.file,
}));

export const revisedK2Catalog = k2.models.map(model => ({
  ...model, k2: true, group: 'Revised K2 · 24Y platform', path: 'generated/revised-k2/' + model.file,
}));
export const portalCatalog = [...revisedK2Catalog, ...revisedKCatalog];

export function catalogFor(mode) {
  if (mode === 'revised-k') return portalCatalog;
  if (mode === 'revised-k-comparison') return [...portalCatalog, ...activeModelCatalog];
  if (mode === 'review') return [...activeModelCatalog, ...archivedModelCatalog];
  return activeModelCatalog;
}

const archivedIds = new Set(archive.releases.flatMap(({ assets }) =>
  assets.map(({ url }) => new URL(url).pathname.split('/').at(-1).replace(/\.glb$/, ''))));
if (archivedIds.size !== archivedModelCatalog.length ||
    archivedModelCatalog.some(({ id }) => !archivedIds.has(id))) {
  throw new Error('The retired model catalogue must match the versioned archive manifest.');
}
