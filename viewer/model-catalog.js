import study from '../geometry/bijamandal_v10_2_hypotheses.json' with { type: 'json' };

export const hypotheses = study.hypotheses;
export const defaultModel = 'v10.1';
export const modelCatalog = [
  { id: 'v10.0', label: 'v10.0 archive', bhumis: 7, targetHeightM: 82.49 },
  { id: defaultModel, label: 'v10.1 baseline', bhumis: 7, targetHeightM: 82.49 },
  ...hypotheses,
];
