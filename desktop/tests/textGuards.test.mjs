import test from 'node:test';
import assert from 'node:assert/strict';
import { hasControlChars, replaceControlChars } from '../src/textGuards.ts';
import { projectName } from '../src/projectsFolder.ts';

test('control characters are found without a control-character regex', () => {
  assert.equal(hasControlChars('Plaque 3 mm'), false);
  for (const code of [0, 9, 10, 13, 31]) assert.equal(hasControlChars(`a${String.fromCharCode(code)}b`), true);
  assert.equal(hasControlChars('a\u007fb'), false);
  assert.equal(hasControlChars('a\u007fb', { del: true }), true);
  assert.equal(hasControlChars('a b', { del: true }), false);
  assert.equal(hasControlChars('a b', { separators: true }), true);
  assert.equal(replaceControlChars('a\u0001b\nc', '?'), 'a?b?c');
});

test('a project name still turns forbidden and control characters into single spaces', () => {
  const name = projectName('/tmp/mo<ti\u0001f>|x.svg', new Date('2026-11-28T10:00:00Z'));
  assert.doesNotMatch(name, /[<>|\u0000-\u001f]/);
  assert.match(name, /mo ti f x/);
});
