import './sourceLoader.mjs';
import assert from 'node:assert/strict';
const { test } = await import('node:test');
const { installDecimalComma, numberFieldText, replacesDecimalComma } = await import('../src/decimalComma.ts');

const numberField = { tagName: 'INPUT', type: 'number' };
const textField = { tagName: 'INPUT', type: 'text' };

function fakeDocument() {
  const listeners = {};
  const inserted = [];
  return {
    listeners,
    inserted,
    addEventListener: (type, listener) => (listeners[type] = listener),
    removeEventListener: (type) => delete listeners[type],
    execCommand: (command, _ui, value) => {
      inserted.push([command, value]);
      return true;
    },
  };
}

test('a comma typed in a number field becomes a decimal point, not a dropped character', () => {
  assert.equal(replacesDecimalComma({ key: ',', target: numberField }), true);
  assert.equal(replacesDecimalComma({ key: ',', target: textField }), false);
  assert.equal(replacesDecimalComma({ key: '.', target: numberField }), false);
  assert.equal(replacesDecimalComma({ key: ',', target: numberField, ctrlKey: true }), false);
  const doc = fakeDocument();
  installDecimalComma(doc);
  let prevented = false;
  doc.listeners.keydown({ key: ',', target: numberField, preventDefault: () => (prevented = true) });
  assert.equal(prevented, true);
  assert.deepEqual(doc.inserted, [['insertText', '.']]);
  doc.listeners.keydown({ key: ',', target: textField, preventDefault: () => assert.fail('text field kept') });
  assert.equal(doc.inserted.length, 1);
});

test('a pasted French number is inserted with a point; plain numbers and text fields are left alone', () => {
  assert.equal(numberFieldText('0,2791'), '0.2791');
  assert.equal(numberFieldText('1\u202f800,5'), '1800.5');
  const doc = fakeDocument();
  const remove = installDecimalComma(doc);
  const paste = (target, text) => {
    let prevented = false;
    doc.listeners.paste({ target, clipboardData: { getData: () => text }, preventDefault: () => (prevented = true) });
    return prevented;
  };
  assert.equal(paste(numberField, '0,2791'), true);
  assert.deepEqual(doc.inserted, [['insertText', '0.2791']]);
  assert.equal(paste(numberField, '12.5'), false);
  assert.equal(paste(textField, '0,2791'), false);
  remove();
  assert.deepEqual(Object.keys(doc.listeners), []);
});
