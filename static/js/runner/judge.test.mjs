import { test } from 'node:test';
import assert from 'node:assert/strict';

import { judge } from './judge.mjs';

test('judge: same output passes', () => {
  assert.deepEqual(judge('1 2\n3\n', '1 2\n3\n'), { pass: true, message: null });
});

test('judge: a different number of spaces passes', () => {
  assert.equal(judge('1 2 3\n', '1    2\t3\n').pass, true);
});

test('judge: spaces at the end of a line pass', () => {
  assert.equal(judge('a b\nc\n', 'a b   \nc  \n').pass, true);
});

test('judge: empty lines pass', () => {
  assert.equal(judge('a\nb\n', '\n\na\n\n\nb').pass, true);
});

test('judge: case does not matter for A-Z', () => {
  assert.equal(judge('YES\n', 'yes\n').pass, true);
});

test('judge: case of a non-ASCII letter matters', () => {
  assert.equal(judge('Ä\n', 'ä\n').pass, false);
});

test('judge: the full-width space U+3000 is not white space', () => {
  const result = judge('1 2\n', '1\u30002\n');
  assert.equal(result.pass, false);
});

test('judge: floats are compared as text', () => {
  assert.equal(judge('1.50\n', '1.5\n').pass, false);
  assert.equal(judge('1.50\n', '1.50\n').pass, true);
});

test('judge: names the line and the value that is different', () => {
  const result = judge('1 2 3\n4 5 6\n', '1 2 3\n4 5 7\n');
  assert.equal(result.pass, false);
  assert.equal(result.message, '第 2 行第 3 個值不同：預期「6」，輸出「7」');
});

test('judge: the line number comes from the student output, with empty lines', () => {
  const result = judge('a b\n', '\na x\n');
  assert.equal(result.message, '第 2 行第 2 個值不同：預期「b」，輸出「x」');
});

test('judge: says what the output is missing', () => {
  const result = judge('1 2\n3 4\n', '1 2\n3\n');
  assert.equal(result.pass, false);
  assert.equal(result.message, '輸出少了 1 個值，第一個少的是「4」');
});

test('judge: an empty output is missing all values', () => {
  assert.equal(judge('1 2\n', '').message, '輸出少了 2 個值，第一個少的是「1」');
});

test('judge: says what the output has too much', () => {
  const result = judge('1\n', '1\n2 3\n');
  assert.equal(result.pass, false);
  assert.equal(result.message, '輸出多了 2 個值，第一個多的是第 2 行第 1 個值「2」');
});
