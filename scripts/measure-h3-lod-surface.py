"""Measure seeded, bidirectional point-to-triangle distances between the accepted H3 study meshes."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import trimesh


def digest(path):
    with path.open('rb') as raw:
        return hashlib.file_digest(raw, 'sha256').hexdigest()


def read_pack(path, expected):
    assert digest(path) == expected['sha256'], path
    scene = trimesh.load(path, force='scene', process=False)
    return {name: scene.geometry[scene.graph[name][1]] for name in scene.graph.nodes_geometry}


def measure(source, target, seed, count, scale):
    # Vertices supplement area-weighted samples so small crests and edges contribute.
    surface, _ = trimesh.sample.sample_surface(source, count, seed=seed)
    generator = np.random.default_rng(seed + 1)
    vertices = generator.choice(len(source.vertices), min(count // 4, len(source.vertices)), replace=False)
    points = np.vstack((surface, source.vertices[vertices]))
    _, distance, _ = trimesh.proximity.closest_point(target, points)
    return distance * scale


def summary(samples):
    return {
        'samples': len(samples),
        'median_m': float(np.median(samples)),
        'p95_m': float(np.quantile(samples, .95)),
        'p99_m': float(np.quantile(samples, .99)),
        'max_m': float(np.max(samples)),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    args = parser.parse_args()
    root = args.directory
    manifest = json.loads((root / 'pack.json').read_text())
    original = read_pack(root / 'full-samples.glb', manifest['fullSamples'])
    proxy = read_pack(root / 'proxy-samples.glb', manifest['proxySamples'])
    full_distances = []
    proxy_distances = []
    records = {}
    for index, row in enumerate(manifest['meshes']):
        label = row['id']
        a = measure(original[label], proxy[label], 8123 + index * 7, 768, row['worldScale'])
        b = measure(proxy[label], original[label], 739 + index * 7, 768, row['worldScale'])
        full_distances.extend(a)
        proxy_distances.extend(b)
        records[label] = {'source': row['source'], 'full_to_proxy': summary(a), 'proxy_to_full': summary(b)}
    distance = {
        'method': 'Area-weighted surface points plus uniform vertices, nearest points on opposite triangles',
        'instances': sum(len(row['names']) for row in manifest['meshes']), 'templates': len(records),
        'full_to_proxy': summary(full_distances), 'proxy_to_full': summary(proxy_distances),
        'per_template': records,
    }
    (root / 'surface-distance.json').write_text(json.dumps(distance, indent=2) + '\n')
    print(distance['full_to_proxy'], distance['proxy_to_full'])


if __name__ == '__main__':
    main()
