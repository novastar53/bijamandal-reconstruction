import { execFile } from 'node:child_process';
import { createHash } from 'node:crypto';
import { createReadStream, createWriteStream } from 'node:fs';
import { link, mkdir, mkdtemp, readFile, rm, stat, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { basename, join, resolve } from 'node:path';
import { Readable } from 'node:stream';
import { pipeline } from 'node:stream/promises';
import { promisify } from 'node:util';
import { activeModelCatalog, approvedChecksums } from '../viewer/model-catalog.js';
import manifest from '../viewer/model-archive.json' with { type: 'json' };

const exec = promisify(execFile);
const { repository, releases } = manifest;
const repoUrl = `https://github.com/${repository}`;
const approval = 'PAGES_MODEL_PUBLIC_APPROVED';
const sha256Pattern = /^[0-9a-f]{64}$/;
const filename = ({ url }) => basename(new URL(url).pathname);

function validateManifest() {
  if (manifest.schemaVersion !== 1) throw new Error('Unsupported model archive manifest');
  const versions = new Set();
  const seen = new Set();
  for (const { version, tag, sourceCommit, sourcePaths, assets } of releases) {
    if (!/^v\d+\.\d+[a-z]?$/.test(version) || tag !== `archive-${version}` ||
        !/^[0-9a-f]{40}$/.test(sourceCommit) || !sourcePaths.length || !assets.length || versions.has(version)) {
      throw new Error(`Invalid archive release ${version}`);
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

async function printActiveChecksums() {
  const checksumFile = await readFile(new URL(approvedChecksums, import.meta.url), 'utf8');
  const approved = new Map(checksumFile.trim().split(/\r?\n/).map(line => {
    const [hash, file] = line.trim().split(/\s+/);
    return [file, hash];
  }));
  for (const asset of releases.flatMap(release => release.assets)) {
    const file = 'generated/' + filename(asset);
    if (approved.has(file) && approved.get(file) !== asset.sha256) {
      throw new Error('Archive checksum differs from the approved checksum for ' + file);
    }
  }
  for (const { id } of activeModelCatalog) {
    const file = 'generated/' + id + '.glb';
    const hash = approved.get(file);
    if (!sha256Pattern.test(hash ?? '')) throw new Error('Missing approved checksum for ' + file);
    console.log(hash + '  ' + file);
  }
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
    await printActiveChecksums();
  } else if (command === 'pending-paths') {
    await printPendingPaths();
  } else if (command === 'verify') {
    for (const release of releases) await verifyRelease(release);
  } else if (command === 'restore' && directory) {
    await restore(directory, modelIds);
  } else if (command === 'publish' && directory) {
    await publish(resolve(directory));
  } else {
    throw new Error('Usage: node scripts/model-archive.mjs active-checksums | pending-paths | verify | restore DIRECTORY [MODEL_ID ...] | publish DIRECTORY');
  }
} catch (error) {
  console.error(error.message);
  process.exitCode = 1;
}
