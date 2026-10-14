import assert from 'node:assert/strict';
import test from 'node:test';
import { loadQuantity, saveQuantity, quantityKey } from '../src/dossierDraft.ts';

function store() {
  const values = new Map();
  return { values, getItem: (key) => values.get(key) ?? null, setItem: (key, value) => values.set(key, value) };
}
test('quantity is recovered for its own project and another project keeps its default', () => {
  const storage = store();
  saveQuantity('A', 4, loadQuantity('A', storage), storage);
  assert.equal(loadQuantity('A', storage).value, 4);
  assert.equal(loadQuantity('B', storage).value, 1);
});
test('blank and fractional quantities remain editable after recovery rather than silently becoming valid', () => {
  const storage = store();
  saveQuantity('A', Number.NaN, loadQuantity('A', storage), storage);
  assert.ok(Number.isNaN(loadQuantity('A', storage).value));
  saveQuantity('A', 1.5, loadQuantity('A', storage), storage);
  assert.equal(loadQuantity('A', storage).value, 1.5);
});
test('a concurrent copy is never overwritten and the current edit stays visible', () => {
  const storage = store(),
    initial = loadQuantity('A', storage);
  saveQuantity('A', 7, initial, storage);
  const refused = saveQuantity('A', 4, initial, storage);
  assert.equal(refused.value, 4);
  assert.match(refused.issue, /autre fenêtre/);
  assert.equal(loadQuantity('A', storage).value, 7);
});
test('incompatible copies and failed storage writes stay intact', () => {
  const storage = store();
  storage.values.set(quantityKey('A'), '{"schema_version":2,"quantity":9}');
  const before = storage.getItem(quantityKey('A'));
  assert.equal(loadQuantity('A', storage).unreadable, true);
  saveQuantity('A', 4, loadQuantity('A', storage), storage);
  assert.equal(storage.getItem(quantityKey('A')), before);
  const denied = {
    getItem: () => null,
    setItem: () => {
      throw Error('denied');
    },
  };
  const copy = saveQuantity('B', 4, loadQuantity('B', denied), denied);
  assert.equal(copy.value, 4);
  assert.match(copy.issue, /session/);
});
