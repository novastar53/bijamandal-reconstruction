"""Assemble and audit the approved mahānāsī in the twelve v10.5d review contexts."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import trimesh as tm

from bijamandal_v9_4_first_bhumi import T
from bijamandal_v10_2_hypotheses import Elevation, PARAMETERS
from bijamandal_v10_3_integration import rotations, verify_export
from bijamandal_v10_4c_integration import ACCEPTED_REPEATS, CARDINALS
from kutastambha_v2 import raster
from mahanasi_v10_5c import APERTURES, accepted_components, components, dimensions
from render_kutastambha_v10_3 import project
from review_v10_3_quadrant import write_csv
from study_v10_4_gavaksha import save_json
from study_v10_5_mahanasi import BOTTOM, GENERATED, MAH, ROOT, TOP, ELEVATION_FRAME, export, reframe
from verify_v10_5b_mahanasi import archive_sections, attachment, measure

REVIEW = GENERATED / "v10.5d-study"
CHECKS = ROOT / "geometry/verification/v10.5d-integration"
MESH = "mahanasi_v10_5d"
ELEVATIONS = {spec["id"].rsplit("-", 1)[1]: Elevation(spec["bhumis"], spec["diminution"], spec["vedi"])
              for spec in PARAMETERS["hypotheses"]}
COLLAR, NECK = "lata collar", "crest-to-lata neck"
CAP_VIEWS = {"elevation": (1., 0., 0.), "oblique north": (1., .37, .17), "oblique south": (1., -.37, .17)}


def old_carving_names():
    source = ROOT / "geometry/verification/v10.5c-study/aperture-b.json"
    east = json.loads(source.read_text())["excluded_east_carving_for_local_substitution"]
    assert len(east) == 19
    return {f"{key.removesuffix('_0')}_{index}" for key in east for index in range(4)}


def prototype():
    accepted = accepted_components()
    approved = APERTURES[1]
    assert (approved.rx * 2, approved.crown, dimensions(approved)["oval_height_m"]) == (.360, .595, 2.010)
    parts = components(approved, accepted)
    return approved, parts, reframe(parts), reframe(accepted)


def cap_visibility(placed, retained):
    """Depth-test the collar and upper neck against the actual surrounding stone."""
    neck = placed[NECK]
    upper = neck.triangles[:, :, 2].min(axis=1) >= BOTTOM + .944*MAH - 1e-6
    cap = tm.util.concatenate((placed[COLLAR], neck.submesh([np.flatnonzero(upper)], append=True)))
    # Coordinates in this pass are east-local, as are the saved section records.
    context = tm.util.concatenate([cap, neck.submesh([np.flatnonzero(~upper)], append=True),
                                   *(mesh for name, mesh in placed.items() if name not in (COLLAR, NECK)), *retained.values()])
    cap_count = len(cap.faces)
    label = np.zeros((len(context.faces), 3), dtype=np.uint8)
    label[:cap_count, 0] = 255
    result = {}
    for name, view in CAP_VIEWS.items():
        points, _ = project(context, view)
        cap_xy = points[:len(cap.vertices), :2]
        scale = 130
        pixels = points[:, :2].copy() * scale - cap_xy.min(axis=0)*scale + 3
        width, height = (np.ceil(np.ptp(cap_xy, axis=0)*scale) + 6).astype(int)
        canvas = np.zeros((height, width, 3), dtype=np.uint8)
        face_screen = pixels[context.faces]
        low, high = face_screen.min(axis=1), face_screen.max(axis=1)
        window = np.flatnonzero((low[:, 0] < width) & (high[:, 0] >= 0) & (low[:, 1] < height) & (high[:, 1] >= 0))
        bare = raster(pixels, points[:, 2].copy(), context.faces, label, np.arange(cap_count), canvas.copy())
        joined = raster(pixels, points[:, 2].copy(), context.faces, label, window, canvas)
        total = int(np.count_nonzero(bare[:, :, 0]))
        exposed = int(np.count_nonzero(joined[:, :, 0]))
        assert total > 0 and exposed == 0, (name, total, exposed)
        result[name] = {"cap_pixels_without_context": total, "visible_cap_pixels": exposed}
    return result


def generate_baseline(archive, placed, path):
    current = set(archive.graph.nodes_geometry)
    stale = old_carving_names()
    if {node for node in current if node.startswith("mahanasi_") and not node.startswith("mahanasi_seat_")} != stale:
        raise ValueError("The superseded carving roster differs from the approved v10.4c archive.")
    kept = current - stale
    scene = tm.Scene(base_frame=archive.graph.base_frame)
    scene.metadata.update(archive.metadata)
    scene.metadata["component_revision"] = "v10.5d"
    for node in sorted(kept):
        pose, key = archive.graph[node]
        scene.geometry[key] = archive.geometry[key]
        scene.graph.update(frame_to=node, matrix=pose, geometry=key)
    model = tm.util.concatenate(list(placed.values()))
    scene.geometry[MESH] = model
    expected = {}
    for index, (direction, rotation) in enumerate(zip(CARDINALS, rotations(), strict=True)):
        node = f"{MESH}_{direction}"
        pose, _ = archive.graph[f"gavaksha_jala_{direction}"]
        seat_pose, _ = archive.graph[f"mahanasi_seat_{index}"]
        assert np.allclose(pose, T @ rotation, atol=1e-7, rtol=0)
        assert np.allclose(pose[:3, :3], seat_pose[:3, :3], atol=1e-7, rtol=0)
        scene.graph.update(frame_to=node, matrix=pose, geometry=MESH)
        expected[node] = (pose, MESH, BOTTOM, TOP)
    scene.export(path)
    return scene, kept, expected


def review_faces(scene, parts, placed, limit, aperture, connections, variant):
    bounds = tm.util.concatenate(list(placed.values())).bounds
    new_nodes = {f"{MESH}_{direction}" for direction in CARDINALS}
    reports, samples = {}, []
    for index, (direction, rotation) in enumerate(zip(CARDINALS, rotations(), strict=True)):
        seat = f"mahanasi_seat_{index}"
        retained, scope = archive_sections(scene, bounds, excluded=new_nodes, to_cardinal=rotation.T)
        fits, _ = measure(scene, parts, placed, limit, opening_air=aperture.air,
                          retained=(retained, scope), seat_name=seat, connections=connections,
                          lower_bearings={"cornice", f"bhadra_transition_course_3_{(index + 1) % 4}"})
        cap = cap_visibility(placed, retained)
        rows = fits.pop("horizontal_planes")
        positive_lata = {"gavaksha_jala_" + direction, f"lata_spine_{index}"}
        assert all(fits["retained_contacts"][name]["max_shared_section_m2"] > 1e-7 for name in positive_lata), direction
        fits.pop("assembly")
        fits.pop("excluded_east_carving_for_local_substitution")
        reports[direction] = {"retained_seat": seat, "horizontal_plane_count": len(rows), "transition_cap": cap, **fits}
        samples.extend({"cardinal": direction, "export": variant, **row} for row in rows)
        print(f"{variant} {direction}: {len(rows)} planes · cap pixels "
              f"{[value['visible_cap_pixels'] for value in cap.values()]}", flush=True)
    return reports, samples


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("full", "optimized", "components"))
    parser.add_argument("hypothesis", nargs="?", choices=ELEVATIONS)
    parser.add_argument("--archives", type=Path, default=GENERATED)
    parser.add_argument("--output", type=Path, default=REVIEW)
    parser.add_argument("--checks", type=Path, default=CHECKS)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    args.checks.mkdir(parents=True, exist_ok=True)
    aperture, parts, placed, limit = prototype()
    connections = attachment(parts)
    if args.stage == "components":
        accepted = accepted_components()
        archives = {}
        for archive in (APERTURES[0], APERTURES[2]):
            destination = args.output / f"archived-shrine-{archive.name.lower()}.glb"
            export(components(archive, accepted), destination, ELEVATION_FRAME)
            with destination.open("rb") as data:
                archives[archive.name] = {"file": destination.name, "sha256": hashlib.file_digest(data, "sha256").hexdigest()}
        source = tm.Scene()
        source.add_geometry(tm.util.concatenate(list(placed.values())), geom_name=MESH, node_name=MESH)
        source.export(args.output / "approved-east-carving.glb")
        save_json(args.output / "integration-plan.json", {"prototype": MESH, "replaced_names": sorted(old_carving_names()),
                  "cardinals": CARDINALS, "repeats": ACCEPTED_REPEATS})
        save_json(args.checks / "approved-component.json", {"aperture": dimensions(aperture), "unfigured_depth_u": .132,
                  "archived_studies": archives, **connections})
        return
    if not args.hypothesis:
        parser.error("Specify h1, h2 or h3 for a full or optimized assembly.")
    key = args.hypothesis
    elevation = ELEVATIONS[key]
    variant = args.stage
    if variant == "full":
        archive = tm.load(args.archives / f"bijamandal_v10_4c-{key}.glb", force="scene")
        destination = args.output / f"bijamandal_v10_5d-{key}.glb"
        generated, kept, expected = generate_baseline(archive, placed, destination)
        scene = tm.load(destination, force="scene")
        verify_export(archive, scene, kept, expected, elevation)
        stone = scene.geometry[MESH]
        assert stone.is_volume and stone.is_winding_consistent
        assert np.array_equal(stone.faces, generated.geometry[MESH].faces)
        assert np.allclose(stone.vertices, generated.geometry[MESH].vertices, atol=2e-6, rtol=0)
        assert np.array_equal(stone.visual.vertex_colors, generated.geometry[MESH].visual.vertex_colors)
        verified = {"removed_only_legacy_carving_nodes": len(old_carving_names()), "retained_nodes": len(kept),
                    "shared_mahanasi_meshes": 1, "unchanged_v10_4c_meshes_and_transforms": True,
                    "glb_bytes": destination.stat().st_size}
    else:
        scene = tm.load(args.output / f"decoded-v10.5d-{key}.glb", force="scene")
        assert abs(scene.extents[1] - elevation.height) < .00003
        verified = {}
    print(f"{key} {variant}: verified GLB at {scene.extents[1]:.5f} m", flush=True)
    reports, samples = review_faces(scene, parts, placed, limit, aperture, connections, variant)
    save_json(args.checks / f"{key}-{variant}.json", {"height_m": float(scene.extents[1]), "repeats_per_face": ACCEPTED_REPEATS[key],
              "extent_m": scene.extents.tolist(), "export": verified, "cardinals": reports})
    write_csv(args.checks / f"{key}-{variant}-sections.csv", samples)


if __name__ == "__main__":
    main()
