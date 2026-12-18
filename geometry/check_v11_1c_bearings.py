"""Measure the plain south face immediately inside each H1 bearing."""
import argparse

import numpy as np
import trimesh


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("full_h1_glb")
    scene = trimesh.load(parser.parse_args().full_h1_glb, force="scene", process=False)
    for band in ("khura", "kumbha", "kalasa"):
        transform, key = scene.graph["access_base_" + band]
        mesh = scene.geometry[key].copy()
        mesh.apply_transform(transform)
        # World coordinates are Y-up, with positive Z toward the south.
        for height in mesh.bounds[:, 1] + np.array([1e-5, -1e-5]):
            lines = trimesh.intersections.mesh_plane(mesh, [0, 1, 0], [0, height, 0])
            left, right = lines[:, 0], lines[:, 1]
            x = 10.175
            hit = ((left[:, 0] - x) * (right[:, 0] - x) <= 0) & (left[:, 0] != right[:, 0])
            a, b = left[hit], right[hit]
            south = a[:, 2] + (x - a[:, 0]) * (b[:, 2] - a[:, 2]) / (b[:, 0] - a[:, 0])
            print(f"{band:8} height {height:.8f} m  south radius {max(south):.8f} m")


if __name__ == "__main__":
    main()
