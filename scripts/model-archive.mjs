import { execFile } from 'node:child_process';
import { createHash } from 'node:crypto';
import { createReadStream, createWriteStream } from 'node:fs';
import { link, mkdir, mkdtemp, readdir, readFile, rm, stat, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { basename, join, resolve } from 'node:path';
import { Readable } from 'node:stream';
import { pipeline } from 'node:stream/promises';
import { promisify } from 'node:util';
import { activeModelCatalog, approvedChecksums, portalCatalog } from '../viewer/model-catalog.js';
import manifest from '../viewer/model-archive.json' with { type: 'json' };

const exec = promisify(execFile);
const { repository, releases } = manifest;
const repoUrl = `https://github.com/${repository}`;
const approval = 'PAGES_MODEL_PUBLIC_APPROVED';
const sha256Pattern = /^[0-9a-f]{64}$/;
const commitPattern = /^[0-9a-f]{40}$/;
const filename = ({ url }) => basename(new URL(url).pathname);

function validateManifest() {
  if (manifest.schemaVersion !== 1) throw new Error('Unsupported model archive manifest');
  const versions = new Set();
  const seen = new Set();
  for (const { version, tag, sourceCommit, sourcePaths, approvedChecksums: approvalRecord, assets } of releases) {
    if (!/^v\d+\.\d+[a-z]?$/.test(version) || tag !== `archive-${version}` ||
        !commitPattern.test(sourceCommit) || !sourcePaths.length || !assets.length || versions.has(version)) {
      throw new Error(`Invalid archive release ${version}`);
    }
    if (!commitPattern.test(approvalRecord?.commit) ||
        !/^docs\/[a-zA-Z0-9._/-]+\.sha256$/.test(approvalRecord?.path) ||
        approvalRecord.path.split('/').includes('..')) {
      throw new Error('Missing pinned approved checksums for ' + version);
    }
    versions.add(version);
    for (const asset of assets) {
      const suffix = asset.hypothesis === null ? '' : `-${String(asset.hypothesis).toLowerCase()}`;
      const name = `${version}${suffix}.glb`;
      if (seen.has(name) || (asset.hypothesis !== null && !/^H[1-9]\d*$/.test(asset.hypothesis)) ||
          asset.url !== `${repoUrl}/releases/download/${tag}/${name}` ||
          !sha256Pattern.test(asset.sha256) || !Number.isSafeInteger(asset.bytes) || asset.bytes <= 0 ||
          !Number.isFinite(asset.heightM) || asset.heightM <= 0) {
        throw new Error(`Invalid archive entry ${asset.url}`);
      }
      seen.add(name);
    }
  }
}

async function digest(file) {
  const hash = createHash('sha256');
  for await (const chunk of createReadStream(file)) hash.update(chunk);
  return hash.digest('hex');
}

async function checkAsset(file, asset) {
  if ((await stat(file)).size !== asset.bytes || (await digest(file)) !== asset.sha256) {
    throw new Error(`Archive byte check failed for ${filename(asset)}`);
  }
}

async function checkExisting(file, asset) {
  try {
    await checkAsset(file, asset);
    return true;
  } catch (error) {
    if (error.code !== 'ENOENT') throw error;
    return false;
  }
}

async function restore(directory, modelIds) {
  const wanted = new Set(modelIds.map(id => `${id}.glb`));
  const assets = releases.flatMap(release => release.assets)
    .filter(asset => !wanted.size || wanted.has(filename(asset)));
  if (wanted.size && assets.length !== wanted.size) throw new Error('Unknown archive model ID');
  const output = resolve(directory);
  await mkdir(output, { recursive: true });
  const staging = await mkdtemp(join(output, '.model-archive-'));
  try {
    const downloaded = [];
    for (const asset of assets) {
      const name = filename(asset);
      if (await checkExisting(join(output, name), asset)) continue;
      const response = await fetch(asset.url, { signal: AbortSignal.timeout(180_000) });
      if (!response.ok || !response.body) throw new Error(`Download failed for ${name} (HTTP ${response.status})`);
      const file = join(staging, name);
      await pipeline(Readable.fromWeb(response.body), createWriteStream(file, { flags: 'wx' }));
      await checkAsset(file, asset);
      downloaded.push(asset);
    }
    for (const asset of downloaded) {
      const name = filename(asset);
      try {
        await link(join(staging, name), join(output, name));
      } catch (error) {
        if (error.code !== 'EEXIST') throw error;
        await checkAsset(join(output, name), asset);
      }
    }
    for (const asset of assets) console.log(`Verified ${filename(asset)}`);
  } finally {
    await rm(staging, { recursive: true, force: true });
  }
}

async function gh(...args) {
  const { stdout } = await exec('gh', [...args, '--repo', repository], { maxBuffer: 1024 * 1024 });
  return stdout.trim();
}

async function releaseInfo(tag) {
  try {
    return JSON.parse(await gh('release', 'view', tag, '--json', 'tagName,targetCommitish,isDraft,assets'));
  } catch (error) {
    if (/release not found/i.test(error.stderr)) return null;
    throw error;
  }
}

function checkRemoteAsset(info, asset) {
  const remote = info.assets.find(item => item.name === filename(asset));
  if (!remote || remote.state !== 'uploaded' || remote.size !== asset.bytes ||
      remote.digest !== `sha256:${asset.sha256}` || (!info.isDraft && remote.url !== asset.url)) {
    throw new Error(`GitHub Release check failed for ${asset.url}`);
  }
}

async function tagCommit(tag) {
  try {
    const ref = 'repos/' + repository + '/git/ref/tags/' + tag;
    const { stdout } = await exec('gh', ['api', ref, '--jq', '.object.sha']);
    return stdout.trim();
  } catch (error) {
    if (/HTTP 404/.test(error.stderr)) return null;
    throw error;
  }
}

async function verifyRelease(release) {
  const info = await releaseInfo(release.tag);
  if (!info || info.isDraft) throw new Error('Public release missing for ' + release.tag);
  if (await tagCommit(release.tag) !== release.sourceCommit) {
    throw new Error('Source tag mismatch for ' + release.tag);
  }
  for (const asset of release.assets) checkRemoteAsset(info, asset);
  console.log(`Verified ${release.tag} on GitHub`);
}

async function publish(directory) {
  const approved = process.env.GITHUB_ACTIONS === 'true'
    ? process.env[approval]
    : await gh('variable', 'get', approval);
  if (approved !== 'true') {
    throw new Error(`Archive publication requires ${approval}=true`);
  }
  await verifyCatalogueContinuity();
  await verifyHistoricalApprovals();
  for (const release of releases) {
    const info = await releaseInfo(release.tag);
    if (info && !info.isDraft) {
      await verifyRelease(release);
      continue;
    }
    const existingTag = await tagCommit(release.tag);
    if (existingTag && existingTag !== release.sourceCommit) {
      throw new Error('Existing tag points to another source for ' + release.tag);
    }
    for (const asset of release.assets) await checkAsset(join(directory, filename(asset)), asset);
    const staging = await mkdtemp(join(tmpdir(), 'bijamandal-release-'));
    try {
      const notes = join(staging, 'release.md');
      const metadata = join(staging, 'model-archive.json');
      await writeFile(metadata, JSON.stringify({ ...manifest, releases: [release] }, null, 2) + '\n');
      const tree = `${repoUrl}/tree/${release.sourceCommit}`;
      const lines = [
        'Permanent archive of the previously published optimized viewer GLBs.',
        'The downloadable GLBs preserve their production SHA-256 checksums.',
        '',
        `[Pinned reconstruction source](${tree})`,
        '',
      ];
      for (const path of release.sourcePaths) {
        const { stdout } = await exec('git', ['cat-file', '-t', release.sourceCommit + ':' + path]);
        const urlType = stdout.trim() === 'tree' ? 'tree' : 'blob';
        lines.push('- [' + path + '](' + repoUrl + '/' + urlType + '/' + release.sourceCommit + '/' + path + ')');
      }
      await writeFile(notes, lines.join('\n') + '\n');
      if (!info) {
        await gh('release', 'create', release.tag, '--target', release.sourceCommit, '--draft',
          '--title', `${release.version} — Reconstruction model archive`, '--notes-file', notes);
      }
      const draft = await releaseInfo(release.tag);
      if (!draft?.isDraft || draft.targetCommitish !== release.sourceCommit) throw new Error(`Archive release changed while staging ${release.tag}`);
      for (const asset of release.assets) {
        if (draft.assets.some(item => item.name === filename(asset))) checkRemoteAsset(draft, asset);
        else await gh('release', 'upload', release.tag, join(directory, filename(asset)));
      }
      const metadataSize = (await stat(metadata)).size;
      const metadataHash = await digest(metadata);
      const draftMetadata = draft.assets.find(item => item.name === 'model-archive.json');
      if (!draftMetadata) await gh('release', 'upload', release.tag, metadata);
      const staged = await releaseInfo(release.tag);
      for (const asset of release.assets) checkRemoteAsset(staged, asset);
      const stagedMetadata = staged.assets.find(item => item.name === 'model-archive.json');
      if (stagedMetadata?.size !== metadataSize || stagedMetadata.digest !== `sha256:${metadataHash}`) {
        throw new Error(`GitHub Release metadata check failed for ${release.tag}`);
      }
      await gh('release', 'edit', release.tag, '--draft=false', '--latest=false');
      await verifyRelease(release);
    } finally {
      await rm(staging, { recursive: true, force: true });
    }
  }
}

function readChecksums(contents) {
  return new Map(contents.trim().split(/\r?\n/).map(line => {
    const [hash, file] = line.trim().split(/\s+/);
    return [file, hash];
  }));
}

async function verifyHistoricalApprovals() {
  const manifests = new Map();
  for (const release of releases) {
    const { commit, path } = release.approvedChecksums;
    const object = commit + ':' + path;
    if (!manifests.has(object)) {
      const { stdout } = await exec('git', ['show', object]);
      manifests.set(object, readChecksums(stdout));
    }
    for (const asset of release.assets) {
      const file = 'generated/' + filename(asset);
      if (manifests.get(object).get(file) !== asset.sha256) {
        throw new Error('Archive checksum differs from historically approved ' + file + ' at ' + object);
      }
    }
  }
}

async function activeChecksums() {
  const approved = readChecksums(await readFile(new URL(approvedChecksums, import.meta.url), 'utf8'));
  return new Map(activeModelCatalog.map(({ id }) => {
    const file = 'generated/' + id + '.glb';
    const hash = approved.get(file);
    if (!sha256Pattern.test(hash ?? '')) throw new Error('Missing approved checksum for ' + file);
    return [file, hash];
  }));
}

async function verifyCatalogueContinuity() {
  const recorded = await activeChecksums();
  for (const { assets } of releases) {
    for (const asset of assets) recorded.set('generated/' + filename(asset), asset.sha256);
  }
  const docs = new URL('../docs/', import.meta.url);
  const ledgers = JSON.parse(await readFile(new URL('model-approval-ledgers.json', docs), 'utf8'));
  const ledgerName = /^v\d+\.\d+[a-z]?(?:-rc\.\d+)?-production-models\.sha256$/;
  if (!Array.isArray(ledgers) || !ledgers.length || new Set(ledgers).size !== ledgers.length ||
      ledgers.some(name => typeof name !== 'string' || !ledgerName.test(name))) {
    throw new Error('Invalid historical production model ledger inventory');
  }
  const files = (await readdir(docs)).filter(name => ledgerName.test(name));
  for (const ledger of ledgers) {
    if (!files.includes(ledger)) throw new Error('Required production checksum ledger is missing: ' + ledger);
  }
  for (const ledger of files) {
    if (!ledgers.includes(ledger)) throw new Error('Register the production checksum ledger in the inventory: ' + ledger);
  }
  for (const ledger of ledgers) {
    const approvals = readChecksums(await readFile(new URL(ledger, docs), 'utf8'));
    for (const [asset, checksum] of approvals) {
      if (!recorded.has(asset)) throw new Error('Previously published model is missing from active and archived catalogues: ' + asset);
      if (recorded.get(asset) !== checksum) throw new Error('Previously published checksum differs in ' + ledger + ': ' + asset);
    }
  }
  console.log('Production checksum continuity verified against ' + ledgers.length + ' ledgers');
}

async function verifyDist(directory, withK) {
  const expected = await activeChecksums();
  if (withK) {
    for (const { path, sha256 } of portalCatalog) expected.set(path, sha256);
  }
  const names = new Set();
  const unexpected = [];
  async function checkDirectory(prefix) {
    for (const entry of await readdir(join(directory, prefix), { withFileTypes: true })) {
      const file = prefix + '/' + entry.name;
      if (withK && ['generated/revised-k','generated/revised-k2'].includes(file) && entry.isDirectory()) await checkDirectory(file);
      else if (entry.isFile() && expected.has(file)) names.add(file);
      else unexpected.push(file);
    }
  }
  await checkDirectory('generated');
  const missing = [...expected.keys()].filter(file => !names.has(file));
  if (unexpected.length || missing.length) {
    throw new Error('Unexpected active bundle contents. Extra: ' + unexpected.join(', ') + '. Missing: ' + missing.join(', '));
  }
  for (const [file, hash] of expected) {
    if (await digest(join(directory, file)) !== hash) throw new Error('Built model checksum mismatch for ' + file);
  }
  console.log('Verified exact contents and checksums for ' + expected.size + ' active GLBs');
}

async function printPendingPaths() {
  for (const release of releases) {
    const info = await releaseInfo(release.tag);
    if (!info || info.isDraft) {
      for (const asset of release.assets) console.log('./generated/' + filename(asset));
    }
  }
}

try {
  validateManifest();
  const [command, directory, ...modelIds] = process.argv.slice(2);
  if (command === 'active-checksums') {
    for (const [file, hash] of await activeChecksums()) console.log(hash + '  ' + file);
  } else if (command === 'verify-dist' || command === 'verify-pages') {
    await verifyDist(directory || 'dist', command === 'verify-pages');
  } else if (command === 'pending-paths') {
    await verifyHistoricalApprovals();
    await printPendingPaths();
  } else if (command === 'continuity') {
    await verifyCatalogueContinuity();
  } else if (command === 'verify') {
    await verifyCatalogueContinuity();
    await verifyHistoricalApprovals();
    for (const release of releases) await verifyRelease(release);
  } else if (command === 'restore' && directory) {
    await restore(directory, modelIds);
  } else if (command === 'publish' && directory) {
    await publish(resolve(directory));
  } else {
    throw new Error('Usage: node scripts/model-archive.mjs active-checksums | verify-dist [DIRECTORY] | verify-pages [DIRECTORY] | pending-paths | continuity | verify | restore DIRECTORY [MODEL_ID ...] | publish DIRECTORY');
  }
} catch (error) {
  console.error(error.message);
  process.exitCode = 1;
}
