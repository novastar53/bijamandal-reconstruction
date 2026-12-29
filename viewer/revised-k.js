import study from '../docs/revised-k/manifest.json' with { type: 'json' };

export const entranceDirections = { south: [0, 1], east: [1, 0], north: [0, -1], west: [-1, 0] };

export const revisedKLayers = {
  base: 'Jagatī & flanking piers',
  stairs: 'Stair flights & landings',
  deck: 'Top paving',
  kumbha: 'Kumbha',
  kalasa: 'Kalaśa',
  portal: 'Portal masonry & caps',
  sill: 'Raised sills',
  through: 'Upper through-stones · T1–T5',
  wall: 'Wall',
  cornice: 'Cornice',
  tower: 'Bhūmis',
  crown: 'Crown',
};

// Use original glTF node names. H2 and H3 share the H1 lower courses.
export function revisedKLayer(name) {
  if (name.startsWith('access_base_k_')) {
    const part = name.split('_')[4];
    return part === 'stairs' || part === 'deck' ? part : 'base';
  }
  if (/^portal_[0-3]_T[1-5]$/.test(name)) return 'through';
  if (/^portal_[0-3]_sill_/.test(name)) return 'sill';
  if (/^(portal_|bhadra_portal_cap_)/.test(name)) return 'portal';
  if (name.includes(' crown_')) return 'crown';
  if (name.includes(' bhumi ')) return 'tower';
  const course = name.match(/^Conjectural H[123] (kumbha|kalasa|wall|cornice) /);
  if (course) return course[1];
  throw new Error(`Unregistered revised K node ${name}.`);
}

export function revisedKNotes(record) {
  const hypothesis = record.label.slice(0, 2);
  const lift = record.k2 ? 0.96 : 0;
  const kind = 'Conjectural reconstruction';
  return [
    {
      id: 'jagati', label: record.k2 ? 'Jagatī K2' : 'Jagatī K', kind, layer: 'base',
      at: record.k2 ? [-8, 4, 18.16] : [14, 4, 22], view: 'orbit',
      description: record.k2 ? 'The walk is at +2.00 m. The 4.10 m pīṭha meets the paving at +6.10 m. These levels are estimates. The four entrances share a 71.50 m span.' : `The four staircases repeat at quarter turns. Opposite stair feet are ${study.stairSpanM.toFixed(2)} m apart. Paving is ${study.pavingM} m above them.`,
    },
    {
      id: 'portal', label: 'Portal', kind, layer: 'portal',
      at: [0, 10.7 + lift, 19.8], view: 'entrance',
      description: `Each entrance has ${study.stonesPerEntrance} solids, including the cap and five upper through-stones. The provisional sill rises ${study.sillRiseM * 1000} mm above paving. Clear passage measures 2.610 × 4.875 m.`,
    },
    {
      id: 'bhumis', label: 'Bhūmis', kind, layer: 'tower',
      at: [8, 40 + lift, 12], view: 'orbit',
      description: `${hypothesis} has ${record.bhumis} bhūmis. All three studies share the first bhūmi. The towers diverge from the second tier upwards.`,
    },
    {
      id: 'crown', label: 'Āmalaka', kind, layer: 'crown',
      at: [0, 68.33, 7.6], view: 'orbit',
      description: `The crown follows the last bhūmi of ${hypothesis}. Its finial reaches ${record.targetHeightM.toFixed(3)} m above the stair foot.`,
    },
  ];
}
