"""Build only the isolated components and two-bhūmi quadrant review studies."""

import argparse
from itertools import combinations
import json
from pathlib import Path

import numpy as np
import trimesh as tm

from bijamandal_v9_4_first_bhumi import T
from kutastambha_v10_3 import NANDI, PRINCIPAL, Slice, build_shrine
from render_kutastambha_v10_3 import isolated_plate

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / 'viewer/generated/v10.3-review'


def export_parts(parts, path):
    scene = tm.Scene()
    for name, mesh in parts.items():
        scene.add_geometry(mesh, node_name=name, geom_name=name, transform=T)
    scene.export(path)
    exported = tm.load(path, force="scene")
    if set(exported.geometry) != set(parts):
        raise ValueError(f"The GLB changed the part roster at {path}")
    if not np.allclose(exported.extents, scene.extents, atol=1e-5, rtol=0):
        raise ValueError(f"The GLB changed the extents at {path}")


def verify_component_attachment(parts):
    """Find positive material overlap between neighboring parts by section."""
    slices = {name: Slice(mesh) for name, mesh in parts.items()}
    neighbors = {name: set() for name in parts}
    for (left, a), (right, b) in combinations(parts.items(), 2):
        low = max(a.bounds[0, 2], b.bounds[0, 2])
        high = min(a.bounds[1, 2], b.bounds[1, 2])
        if high - low <= 1e-8:
            continue
        if any(slices[left].footprint(z).intersection(slices[right].footprint(z)).area > 1e-8
               for z in np.linspace(low, high, 13)[1:-1]):
            neighbors[left].add(right)
            neighbors[right].add(left)
    connected = {"shaft"}
    remaining = ["shaft"]
    while remaining:
        new = neighbors[remaining.pop()] - connected
        connected.update(new)
        remaining.extend(new)
    if len(connected) != len(parts):
        raise ValueError(f"Detached stone parts: {', '.join(sorted(set(parts) - connected))}")
    return sum(map(len, neighbors.values())) // 2


def build_isolated(output_dir, figures_dir, *, builder=build_shrine, version="v10.3", notes=None):
    components = {kind: builder(kind) for kind in ("principal", "nandi")}
    summary = {}
    for kind, profile in (("principal", PRINCIPAL), ("nandi", NANDI)):
        parts = components[kind]
        for name, mesh in parts.items():
            if not (mesh.is_watertight and mesh.is_winding_consistent and mesh.volume > 0):
                raise ValueError(f"{kind} {name}: expected a positive, closed and consistently wound solid")
        extent = tm.util.concatenate(list(parts.values())).extents
        if not np.isclose(extent[2], 1, atol=1e-8, rtol=0):
            raise ValueError(f"{kind}: expected normalized height of 1 m")
        export_parts(parts, output_dir / f"{kind}.glb")
        summary[kind] = {
            "normalized_extents_m": extent.round(8).tolist(),
            "vertical_shares": {
                "roof": round(1 - profile.roof_start, 8),
                "shaft": profile.shaft,
                "pillar_mouldings": round(profile.foot + profile.capital, 8),
            },
            "closed_parts": len(parts),
            "positive_overlap_connections": verify_component_attachment(parts),
        }
    isolated_plate(components, figures_dir / f"{version}-isolated-components.png", version=version, notes=notes)
    (output_dir / "isolated-checks.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("isolated", "quadrants", "all"), default="all", nargs="?")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--figures-dir", type=Path)
    args = parser.parse_args()
    figures = args.figures_dir if args.figures_dir else args.output_dir
    args.output_dir.mkdir(parents=True, exist_ok=True)
    figures.mkdir(parents=True, exist_ok=True)
    if args.stage in ("isolated", "all"):
        build_isolated(args.output_dir, figures)
    if args.stage in ("quadrants", "all"):
        from review_v10_3_quadrant import build_quadrants
        build_quadrants(args.output_dir, figures, export_parts)


if __name__ == '__main__':
    main()
