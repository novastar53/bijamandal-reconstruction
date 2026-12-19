export const layers = {
  base: 'Platform & stairs',
  wall: 'Wall & portals',
  jangha: 'Jaṅghā detail',
  bhadra: 'Cardinal bhadras',
  tower: 'Bhūmis & miniature shrines',
  refined: 'Refined kūṭastambhas',
  jala: 'Gavākṣa jāla',
  mahanasi: 'Mahānāsī',
  relief: 'Mahānāsīs & latās',
  crown: 'Crown',
  other: 'Other geometry',
};

export function layerOf(name) {
  if (/^kutastambha_/i.test(name)) return 'refined';
  if (/^gavaksha_jala(?:_|$)/i.test(name)) return 'jala';
  if (/^mahanasi_v10_5d(?:_|$)/i.test(name)) return 'mahanasi';
  if (/^bhadra_/i.test(name)) return 'bhadra';
  if (/^crown_/i.test(name)) return 'crown';
  if (/^(lata_|mahanasi_)/i.test(name)) return 'relief';
  if (/^jangha_v10_6e(?:_|$)/i.test(name)) return 'jangha';
  if (/^(old_wall|access_wall|access_facade|portal_)/i.test(name)) return 'wall';
  if (/^(access_base|access_stair|access_cheek)/i.test(name)) return 'base';
  if (/^[sn][1-4]-[1-6](?:_|$)|^(cornice|tier_backing|upper_backing)/i.test(name)) return 'tower';
  return 'other';
}

// Model coordinates are metres, Y up. The south entrance faces +Z.
export const annotations = [
  {
    id: 'jagati', label: 'Jagatī', kind: 'Platform estimate', layer: 'base',
    at: [8, 4.5, 24], view: 'entrance',
    description: 'The raised platform follows the surviving masonry. Its approximately 51 m width and 5.14 m height are model estimates.',
  },
  {
    id: 'portal', label: 'Cardinal portal', kind: 'Conjecture', layer: 'wall',
    at: [0, 9, 20.1], view: 'entrance',
    description: 'Two stair flights reach a threshold at 5.14 m. The lowered sanctum, four open entrances and 9 m frames are features of the reconstruction.',
  },
  {
    id: 'bhadra', label: 'Cardinal bhadra', kind: 'v10.1 conjecture', layer: 'bhadra',
    at: [0, 18.4, 18.4], view: 'entrance',
    description: 'A blind gavākṣa, paired pilasters, and stepped mouldings link each portal to the mahānāsī above. The recessed field is left empty.',
  },
  {
    id: 'mahanasi', label: 'Mahānāsī', kind: 'Comparative reconstruction', layer: 'relief',
    at: [0, 25.7, 18.4], view: 'entrance',
    description: 'The large cardinal pediment continues into the latā, the vertical band of interlocking gavākṣas running up the tower.',
  },
  {
    id: 'bhumis', label: 'Bhūmis', kind: 'Comparative reconstruction', layer: 'tower',
    at: [9, 40, 12.6], view: 'orbit',
    description: 'Tiers of miniature shrines (kūṭastambhas) flank the cardinal bands. The layout is drawn from Bhūmija comparanda.',
  },
  {
    id: 'crown', label: 'Āmalaka', kind: 'Comparative reconstruction', layer: 'crown',
    at: [0, 72, 7.6], view: 'orbit',
    description: 'A ribbed stone disc crowns the tower above the upper platform and neck, beneath the finial.',
  },
];

export function annotationsFor(version) {
  if (!/^v(10\.9e|11\.0f|11\.1c-rc\.1)-/.test(version)) return annotations;
  return annotations.map(note => {
    if (note.id === 'portal') {
      return {
        ...note,
        kind: 'Adopted reconstruction hypothesis',
        description: 'The sarvatobhadra study gives all four cardinal entrances working passages and matching carved surrounds. The original number of sanctum entrances remains uncertain.',
      };
    }
    if (note.id === 'bhadra') {
      return {
        ...note,
        label: 'Cardinal devakoṣṭha',
        kind: 'Comparative reconstruction',
        description: 'An unfigured devakoṣṭha, its pedestal and layered mouldings form the wall shrine above each doorway, below the retained mahānāsī.',
      };
    }
    return note;
  });
}
