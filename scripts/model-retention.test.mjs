import assert from 'node:assert/strict';
import { execFileSync, spawnSync } from 'node:child_process';
import { cpSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import test from 'node:test';

const inventory = 'docs/model-approval-ledgers.json';
const required = JSON.parse(readFileSync(inventory, 'utf8'));
const inputs = [
  'geometry/bijamandal_v10_2_hypotheses.json',
  'viewer/model-archive.json',
  'viewer/model-catalog.js',
  'scripts/model-archive.mjs',
  inventory,
  ...required.map(ledger => join('docs', ledger)),
];

function checkout(t) {
  const directory = mkdtempSync(join(tmpdir(), 'bijamandal-continuity-'));
  t.after(() => rmSync(directory, { recursive: true, force: true }));
  for (const path of inputs) {
    const destination = join(directory, path);
    mkdirSync(dirname(destination), { recursive: true });
    cpSync(path, destination);
  }
  return directory;
}

function run(directory) {
  return spawnSync(process.execPath, [join(directory, 'scripts/model-archive.mjs'), 'continuity'], { encoding: 'utf8' });
}

function resultWithLedger(t, ledgerLine) {
  const directory = checkout(t);
  const added = 'v999.0-production-models.sha256';
  writeFileSync(join(directory, 'docs', added), ledgerLine + '\n');
  writeFileSync(join(directory, inventory), JSON.stringify([...required, added]));
  return run(directory);
}

test('the released selection and archives cover the previous approval ledgers', () => {
  const result = execFileSync(process.execPath, ['scripts/model-archive.mjs', 'continuity'], { encoding: 'utf8' });
  assert.match(result, /Production checksum continuity verified/);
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

test('the release preflight rejects a missing required ledger', t => {
  const directory = checkout(t);
  const ledger = required[0];
  rmSync(join(directory, 'docs', ledger));
  const result = run(directory);
  assert.equal(result.status, 1);
  assert.ok(result.stderr.includes('Required production checksum ledger is missing: ' + ledger));
});
