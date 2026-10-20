import { test } from 'node:test';
import assert from 'node:assert/strict';
import { verdictBadge, verdictRows } from '../src/verdictDisplay.ts';

const line = (criterion, label, status, extra = {}) => ({
  criterion,
  label,
  status,
  status_label: status === 'ok' ? 'Conforme selon les seuils provisoires' : 'À faire valider',
  source: 'default',
  source_text: 'valeurs provisoires par défaut',
  finding_indices: [],
  codes: [],
  detail: '',
  ...extra,
});
const findings = [{ code: 'CLOSE_CUTS' }, { code: 'THIN_METAL' }];
const verdict = {
  schema_version: 1,
  status: 'review',
  label: 'À faire valider',
  source: 'default',
  criteria: [
    line('cutting', 'Découpe', 'review', { finding_indices: [0, 1], codes: ['CLOSE_CUTS', 'THIN_METAL'] }),
    line('stiffness', 'Rigidité', 'ok'),
    line('flatness', 'Planéité', 'ok'),
    line('format', 'Format', 'ok'),
    line('thickness', 'Épaisseur', 'ok'),
    line('handling', 'Manutention', 'ok'),
  ],
};

test('six lines carry their findings, icon and cited source', () => {
  const rows = verdictRows(verdict, findings);
  assert.deepEqual(
    rows.map((row) => row.label),
    ['Découpe', 'Rigidité', 'Planéité', 'Format', 'Épaisseur', 'Manutention'],
  );
  assert.deepEqual(rows[0].findings, findings);
  assert.equal(rows[0].icon, '◐');
  assert.equal(rows[0].tone, 'warning');
  assert.equal(rows[1].icon, '✓');
  assert.equal(rows[1].source, 'Source des seuils : valeurs provisoires par défaut');
  assert.match(rows[1].statusLabel, /seuils provisoires/);
  assert.deepEqual(verdictBadge(verdict), { label: 'À faire valider', tone: 'warning' });
});

test('an older analysis without verdict keeps the previous display', () => {
  assert.equal(verdictRows(undefined, findings), null);
  assert.equal(verdictRows({ schema_version: 2, criteria: [] }, findings), null);
});
