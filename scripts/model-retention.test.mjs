import assert from 'node:assert/strict';
import { execFileSync, spawnSync } from 'node:child_process';
import { cpSync, mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import test from 'node:test';

const inputs = [
  'geometry/bijamandal_v10_2_hypotheses.json',
  'viewer/model-archive.json',
  'viewer/model-catalog.js',
  'scripts/model-archive.mjs',
  'docs/v10.5d-production-models.sha256',
  'docs/v10.6e-production-models.sha256',
];

function resultWithLedger(t, ledgerLine) {
  const directory = mkdtempSync(join(tmpdir(), 'bijamandal-continuity-'));
  t.after(() => rmSync(directory, { recursive: true, force: true }));
  for (const path of inputs) {
    const destination = join(directory, path);
    mkdirSync(dirname(destination), { recursive: true });
    cpSync(path, destination);
  }
  writeFileSync(join(directory, 'docs/v10.7-production-models.sha256'), ledgerLine + '\n');

  return spawnSync(process.execPath, [join(directory, 'scripts/model-archive.mjs'), 'continuity'], { encoding: 'utf8' });
}

test('the released selection and archives cover the previous approval ledgers', () => {
  const result = execFileSync(process.execPath, ['scripts/model-archive.mjs', 'continuity'], { encoding: 'utf8' });
  assert.match(result, /continuity verified against 2 ledgers/);
});

test('the release preflight rejects a dropped approved model', t => {
  const result = resultWithLedger(t, 'a'.repeat(64) + '  generated/previous-release.glb');
  assert.equal(result.status, 1);
  assert.match(result.stderr, /model is missing from active and archived catalogues/);
});

test('the release preflight rejects a changed approved checksum', t => {
  const result = resultWithLedger(t, 'a'.repeat(64) + '  generated/v10.0.glb');
  assert.equal(result.status, 1);
  assert.match(result.stderr, /Previously published checksum differs/);
});
