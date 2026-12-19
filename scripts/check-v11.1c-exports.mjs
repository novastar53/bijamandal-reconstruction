import assert from 'node:assert/strict';
import {readFile, writeFile} from 'node:fs/promises';
import {join} from 'node:path';
import {createHash} from 'node:crypto';
import {parseArgs} from 'node:util';
import {NodeIO} from '@gltf-transform/core';
import {EXTMeshoptCompression} from '@gltf-transform/extensions';
import {MeshoptDecoder} from 'meshoptimizer';
import {digest, meshNodes, snapshot} from './glb-integration.mjs';

const {positionals: [directory, ...hypotheses], values: {against, report}} = parseArgs({
  allowPositionals: true,
  options: {against: {type: 'string'}, report: {type: 'string'}},
});
assert(directory && hypotheses.length && hypotheses.every(h => ['h1', 'h2', 'h3'].includes(h)),
  'Usage: node scripts/check-v11.1c-exports.mjs DIRECTORY h1 h2 h3 [--against ORIGINAL_DIRECTORY] [--report JSON]');
const repaired = new Map([
  ['access_base_khura', 8],
  ['access_base_kumbha', 8],
  ['access_base_kalasa', 28],
]);
const repairedNames = new Set(repaired.keys());
const bands = new Set('jadyakumbha karnaka pattika antarapatra kapotali khura kumbha kalasa'
  .split(' ').map(name => 'access_base_' + name));
await MeshoptDecoder.ready;
const io=new NodeIO().registerExtensions([EXTMeshoptCompression]).registerDependencies({'meshopt.decoder':MeshoptDecoder});

function count(map, key, direction) {
  const entry = map.get(key);
  if (entry) {
    entry.count++;
    entry.balance += direction;
  } else {
    map.set(key, {count: 1, balance: direction});
  }
}

function exactTopology(node, positionIds = new Map()) {
  const [primitive] = node.getMesh().listPrimitives();
  assert.equal(node.getMesh().listPrimitives().length, 1);
  assert.equal(primitive.getMode(), 4);
  const positions = primitive.getAttribute('POSITION').getArray();
  const indices = primitive.getIndices().getArray();
  assert(positions instanceof Float32Array);
  const ids = new Uint32Array(positions.length / 3);
  for (let i = 0; i < positions.length; i += 3) {
    const point = positions.subarray(i, i + 3);
    assert(point.every(Number.isFinite));
    // Decimal keys compare decoded float positions exactly, with either zero sign.
    const key = point.join('/');
    if (!positionIds.has(key)) positionIds.set(key, positionIds.size);
    ids[i / 3] = positionIds.get(key);
  }
  const faces = new Map();
  const edges = new Map();
  for (let i = 0; i < indices.length; i += 3) {
    const [ai, bi, ci] = indices.subarray(i, i + 3);
    assert(ai < ids.length && bi < ids.length && ci < ids.length, node.getName());
    const [a, b, c] = [ids[ai], ids[bi], ids[ci]];
    assert(a !== b && a !== c && b !== c, node.getName() + ': collapsed triangle after exact welding');
    const key = [a, b, c].sort((x, y) => x - y).join('/');
    const direction = ((a > b) ^ (a > c) ^ (b > c)) ? -1 : 1;
    count(faces, key, direction);
    for (const [start, end] of [[a, b], [b, c], [c, a]]) {
      count(edges, start < end ? start + '/' + end : end + '/' + start, start < end ? 1 : -1);
    }
  }
  const summary = {
    vertices: positions.length / 3,
    triangles: indices.length / 3,
    coincidentFaceGroups: 0,
    boundaryEdges: 0,
    nonManifoldEdges: 0,
    fourFaceEdges: 0,
    inconsistentWindingEdges: 0,
  };
  for (const face of faces.values()) summary.coincidentFaceGroups += Number(face.count > 1);
  for (const edge of edges.values()) {
    summary.boundaryEdges += Number(edge.count === 1);
    summary.nonManifoldEdges += Number(edge.count > 2);
    summary.fourFaceEdges += Number(edge.count === 4);
    summary.inconsistentWindingEdges += Number(edge.balance !== 0);
  }
  return {faces, positionIds, summary};
}

function compareFaces(before, after, name) {
  let pairs = 0;
  for (const [key, face] of before.faces) {
    const kept = after.faces.get(key);
    if (face.count === 1) {
      assert.deepEqual(kept, face, name + ': retained triangle or winding changed');
    } else {
      assert(face.count === 2 && face.balance === 0 && kept === undefined, name + ': affected an unpaired face');
      pairs++;
    }
  }
  assert.equal(after.faces.size, before.faces.size - pairs, name + ': unexpected new face');
  assert.equal(pairs, repaired.get(name), name);
  return pairs;
}

async function pinnedDocument(path, manifest) {
  const bytes = await readFile(path);
  assert.equal(bytes.length, manifest.bytes, path);
  assert.equal(createHash('sha256').update(bytes).digest('hex'), manifest.sha256, path);
  return io.readBinary(bytes);
}

let reference;
const contexts=new Map();
const results = [];
for(const h of hypotheses) for(const format of ['full','web']){
  const filename = format + '-v11.1c-' + h + '.glb';
  const file = join(directory, filename);
  const manifest = JSON.parse(await readFile(file + '.json'));
  assert.equal(manifest.file, filename);
  assert.deepEqual(new Set(manifest.updatedNodes), bands);
  const doc = await pinnedDocument(file, manifest);
  const nodes = meshNodes(doc);
  const mouldings = nodes.filter(node => bands.has(node.getName()));
  const state = new Map(mouldings.map(node => [node.getName(), [digest(node.getMesh()), node.getWorldMatrix()]]));
  assert.equal(state.size, bands.size);
  reference??=state;
  assert.deepEqual(state,reference);
  const entrances=nodes.filter(n=>/^(access_|portal_[0-3]_)/.test(n.getName()));
  const context=new Map(entrances.map(n=>[n.getName(),[digest(n.getMesh()),n.getWorldMatrix()]]));
  if(contexts.has(format)) assert.deepEqual(context,contexts.get(format));
  else contexts.set(format,context);
  const row = {file: filename, sha256: manifest.sha256, placements: nodes.length,
    matchingBaseAndEntranceNodes: context.size, bands: {}};
  let oldBands;
  if (against) {
    const original = JSON.parse(await readFile(new URL('../docs/research/v11.1c/' + filename + '.json', import.meta.url)));
    const old = await pinnedDocument(join(against, filename), original);
    const retained = snapshot(doc, repairedNames);
    assert.deepEqual(retained, snapshot(old, repairedNames), 'Unaffected geometry or placement changed');
    assert.equal(meshNodes(old).length, row.placements);
    assert.equal(original.sourceSHA256, manifest.sourceSHA256);
    oldBands = new Map(meshNodes(old).filter(node => repairedNames.has(node.getName()))
      .map(node => [node.getName(), node]));
    row.originalSHA256 = original.sha256;
    row.exactUnaffectedPlacements = retained.size;
  }
  for (const node of mouldings) {
    const name = node.getName();
    const decoded = exactTopology(node);
    const stats = decoded.summary;
    assert.equal(stats.coincidentFaceGroups, 0, name + ': coincident decoded triangle positions');
    assert.equal(stats.boundaryEdges + stats.nonManifoldEdges + stats.inconsistentWindingEdges, 0,
      name + ': welded edges must have two oppositely directed faces');
    if (oldBands?.has(name)) {
      const original = oldBands.get(name);
      assert.deepEqual(original.getWorldMatrix(), node.getWorldMatrix(), name);
      const legacy = exactTopology(original, decoded.positionIds);
      stats.removedOpposingPairs = compareFaces(legacy, decoded, name);
      stats.originalFourFaceEdges = legacy.summary.fourFaceEdges;
    }
    row.bands[name] = stats;
  }
  results.push(row);
  console.log(filename, context.size, 'matching base and entrance placements, eight closed welded mouldings');
}
if (report) await writeFile(report, JSON.stringify(results, null, 2) + '\n');
