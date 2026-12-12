import study from '../geometry/bijamandal_v10_2_hypotheses.json' with { type: 'json' };

export const hypotheses = [
  ...study.hypotheses.map((model) => ({
    ...model, id: model.id.replace('v10.2', 'v10.3'), group: 'v10.3 refined kūṭastambhas',
  })),
  ...study.hypotheses.map((model) => ({ ...model, group: 'v10.2 elevation hypotheses' })),
];
const lataModels = study.hypotheses.map((model) => ({
  ...model, id: model.id.replace('v10.2', 'v10.4c'), group: 'v10.4c cardinal latās',
}));
const mahanasiModels = study.hypotheses.map((model) => ({
  ...model, id: model.id.replace('v10.2', 'v10.5d'), group: 'v10.5d cardinal mahānāsīs',
}));
const janghaModels = study.hypotheses.map((model) => ({
  ...model,
  id: model.id.replace('v10.2', 'v10.6e'),
  group: 'v10.6e integrated jaṅghā',
}));
export const defaultModel = janghaModels[0].id;
export const modelCatalog = [
  ...janghaModels,
  ...mahanasiModels,
  ...lataModels,
  ...hypotheses,
  { id: 'v10.1', label: 'v10.1 baseline', bhumis: 7, targetHeightM: 82.49 },
  { id: 'v10.0', label: 'v10.0 archive', bhumis: 7, targetHeightM: 82.49 },
];
