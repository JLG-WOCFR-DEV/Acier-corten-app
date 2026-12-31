import { test } from 'node:test';
import assert from 'node:assert/strict';
import { flatnessRows } from '../src/flatnessDisplay.ts';

const flatness = {
  wind_pressure_kN_m2: 0.6,
  supports: {
    vertical_edges: {
      span_mm: 900,
      deflection_mm: 10.8,
      deflection_limit_mm: 9,
      max_stress_MPa: 40.5,
      yield_ratio: 0.114,
    },
  },
  max_local_cut_density_m_per_m2: 13.3,
  cut_density_limit_m_per_m2: 60,
  max_local_open_percent: 67.8,
  window_mm: 150,
  mass_kg: 38.2,
  handling_limit_kg: 25,
};

test('indicators read in plain French with the wind case first', () => {
  const rows = flatnessRows({ flatness });
  assert.deepEqual(
    rows.map((row) => row.label),
    ['Vent entre deux poteaux', 'Densité de coupe', 'Ajour local', 'Manutention'],
  );
  assert.equal(rows[0].value, '11 % de la limite élastique');
  assert.match(rows[0].detail, /flèche 10,8 mm \(portée \/ 83\)/);
  assert.equal(rows[3].value, 'À deux personnes');
  assert.ok(rows.every((row) => !row.alert));
});

test('a wind ratio above two thirds is an alert even below the elastic limit', () => {
  const rows = flatnessRows({
    flatness: { ...flatness, supports: { vertical_edges: { ...flatness.supports.vertical_edges, yield_ratio: 0.82 } } },
  });
  assert.ok(rows[0].alert);
  assert.match(rows[0].detail, /Marge faible/);
});

test('yield beyond the limit, dense cuts and an unsupported section are alerts', () => {
  const rows = flatnessRows({
    flatness: {
      ...flatness,
      max_local_cut_density_m_per_m2: 70,
      supports: { vertical_edges: { ...flatness.supports.vertical_edges, max_stress_MPa: 454, yield_ratio: 1.28 } },
    },
  });
  assert.ok(rows[0].alert && rows[1].alert);
  const open = flatnessRows({
    flatness: { ...flatness, supports: { vertical_edges: { span_mm: 900, deflection_mm: null, yield_ratio: null } } },
  });
  assert.equal(open[0].value, 'Non porté');
  assert.ok(open[0].alert);
});

test('older analyses without indicators show nothing', () => {
  assert.equal(flatnessRows({ mass_kg: 3 }), null);
  assert.equal(flatnessRows(undefined), null);
});

test('handling agrees with the verdict at one-person, two-person and lifting limits', () => {
  for (const [mass, limit, value, alert] of [
    [25, 25, 'Une personne', false],
    [25.1, 25, 'À deux personnes', false],
    [50, 25, 'À deux personnes', false],
    [50.1, 25, 'Moyen de levage à prévoir', true],
    [90, 25, 'Moyen de levage à prévoir', true],
    [60, 30, 'À deux personnes', false],
    [60.1, 30, 'Moyen de levage à prévoir', true],
  ]) {
    const row = flatnessRows({ flatness: { mass_kg: mass, handling_limit_kg: limit } })[0];
    assert.equal(row.value, value, `${mass} kg with a ${limit} kg reference`);
    assert.equal(row.alert, alert);
    assert.match(row.detail, /repère provisoire/);
  }
});

test('the wind row names the source of the elastic limit', () => {
  const posts = { ...flatness.supports.vertical_edges, max_stress_MPa: 40.5, yield_ratio: 0.172 };
  const project = flatnessRows({
    flatness: {
      ...flatness,
      supports: { vertical_edges: posts },
      yield_MPa: 235,
      yield_source: 'project_material',
      yield_source_text: 'EN 10025-2:2019, S235JR, ReH minimale pour t ≤ 16 mm',
    },
  });
  assert.equal(project[0].value, '17 % de la limite élastique');
  assert.match(project[0].detail, /Limite élastique : EN 10025-2:2019, S235JR/);
  const fallback = flatnessRows({
    flatness: {
      ...flatness,
      yield_MPa: 355,
      yield_source: 'provisional_default',
      yield_source_text: 'S355J2W (EN 10025-5, t ≤ 16 mm) : valeur provisoire par défaut, pas celle du projet',
    },
  });
  assert.equal(fallback[0].value, '11 % de la limite élastique');
  assert.match(fallback[0].detail, /valeur provisoire par défaut/);
});

test('without a yield strength the wind row shows the stress alone, without alert', () => {
  const rows = flatnessRows({
    flatness: {
      ...flatness,
      supports: { vertical_edges: { ...flatness.supports.vertical_edges, max_stress_MPa: 454, yield_ratio: null } },
      yield_MPa: null,
      yield_source: 'missing_from_project_material',
      yield_source_text: 'Limite élastique non renseignée dans la matière du projet',
    },
  });
  assert.equal(rows[0].value, '454 MPa');
  assert.match(rows[0].detail, /Limite élastique non renseignée dans la matière du projet/);
  assert.doesNotMatch(rows[0].detail, /%/);
  assert.equal(rows[0].alert, false);
});

test('a design wind with cp_net and γ alerts at the elastic limit and cites the site', () => {
  const designed = {
    ...flatness,
    cp_net: 1.3,
    load_factor: 1.5,
    design_pressure_kN_m2: 1.17,
    site_supports: 'top_bottom_rails',
    governing_support: 'horizontal_edges',
    site_text:
      'vent 0,6 kN/m² (vent de référence provisoire, à établir pour le site); cp_net 1,3 (mur isolé plein, EN 1991-1-4 §7.4.1, à confirmer)',
    supports: { horizontal_edges: { ...flatness.supports.vertical_edges, span_mm: 1800, yield_ratio: 0.82 } },
  };
  const [row] = flatnessRows({ flatness: designed });
  assert.equal(row.label, 'Vent entre rails haut et bas');
  assert.equal(row.alert, false);
  assert.match(row.detail, /Vent de calcul 0,6 × 1,3 × 1,5 = 1,17 kN\/m² \(vent × cp_net × γ\)/);
  assert.match(row.detail, /entre les rails/);
  assert.match(row.detail, /EN 1991-1-4 §7.4.1, à confirmer/);
  assert.doesNotMatch(row.detail, /Marge faible/);
  const over = flatnessRows({
    flatness: {
      ...designed,
      supports: { horizontal_edges: { ...designed.supports.horizontal_edges, yield_ratio: 1.2 } },
    },
  });
  assert.ok(over[0].alert);
});

test('a porous panel cites the lattice coefficient instead of cp_net', () => {
  const rows = flatnessRows({
    flatness: {
      wind_pressure_kN_m2: 0.6,
      cp_net: 1.3,
      load_factor: 1.5,
      solidity: 0.43,
      pressure_coefficient: 0.86,
      pressure_coefficient_rule: 'porous_lattice',
      design_pressure_kN_m2: 0.774,
      supports: { vertical_edges: { span_mm: 900, deflection_mm: 12, max_stress_MPa: 300, yield_ratio: 0.84 } },
    },
  });
  assert.match(
    rows[0].detail,
    /0,6 × 0,86 × 1,5 = 0,77 kN\/m² \(vent × coefficient de paroi ajourée 2 × 43 % de plein × γ\)/,
  );
});

test('a global open area beyond its provisional mark is an alert', () => {
  const row = (open) =>
    flatnessRows({ flatness: { ...flatness, open_percent: open, max_open_percent: 50 } }).find(
      (r) => r.label === 'Ajour global',
    );
  assert.equal(row(56.6).value, '57 % de vide');
  assert.equal(row(56.6).alert, true);
  assert.match(row(56.6).detail, /Repère provisoire de 50 %/);
  assert.equal(row(43.8).alert, false);
  // Older analyses carry no global figure: the row is left out.
  assert.equal(row(undefined), undefined);
});

test('a declared traverse is shown as checked, too weak, or not counted', () => {
  const stiffener = (status, extra = {}) => ({
    flatness: { supports: { horizontal_stiffeners: { stiffener: { status, ...extra } } } },
  });
  const measured = { span_mm: 2000, max_stress_MPa: 147, yield_MPa: 235, deflection_mm: 14.6, deflection_limit_mm: 20 };
  const row = (metrics) => flatnessRows(metrics).find((item) => item.label === 'Traverse horizontale');
  const ok = row(stiffener('verified', measured));
  assert.equal(ok.alert, false);
  assert.match(ok.detail, /2\s000 mm : 147 MPa pour 235 MPa admis/);
  const weak = row(stiffener('insufficient', { ...measured, deflection_mm: 185 }));
  assert.ok(weak.alert);
  assert.match(weak.detail, /n’est pas comptée comme appui/);
  const blind = row(stiffener('unverified'));
  assert.ok(blind.alert);
  assert.equal(blind.value, 'Non vérifiée');
});

test('a stress under the limit is an alert when the corners of the photograph decide', () => {
  const alert = (corner_placement) =>
    flatnessRows({
      flatness: {
        load_factor: 1.5,
        cp_net: 1.3,
        design_pressure_kN_m2: 1.17,
        supports: { vertical_edges: { span_mm: 900, deflection_mm: 12, max_stress_MPa: 320, yield_ratio: 0.9 } },
        corner_placement,
      },
    })[0].alert;
  assert.equal(alert(undefined), false);
  assert.equal(alert({ decides: false }), false);
  assert.equal(alert({ decides: true }), true);
});
