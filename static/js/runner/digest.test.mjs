import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

import { normalize, digest } from './digest.mjs';

const { vectors } = JSON.parse(
  readFileSync(new URL('./digest_vectors.json', import.meta.url), 'utf8'),
);

for (const vector of vectors) {
  test(`normalize: ${vector.name}`, () => {
    assert.equal(normalize(vector.text), vector.normalized);
  });

  test(`digest: ${vector.name}`, async () => {
    assert.equal(await digest(vector.salt, vector.text), vector.digest);
  });
}
