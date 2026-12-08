"""Build one east-face latā study per pitch strategy for each v10.3 hypothesis."""

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import trimesh as tm
from PIL import Image, ImageDraw
from shapely import affinity, union_all
from shapely.geometry import MultiPoint, box

from bijamandal_v9_2_base import inputs
from bijamandal_v9_4_first_bhumi import T, Ti, rad
from bijamandal_v10_2_hypotheses import LATA_BOTTOM, PARAMETERS, Elevation
from gavaksha_v10_4 import MOTIF_WIDTH, REPEAT
from kutastambha_v10_3 import Slice
from lata_v10_4c import DETAIL, MAHA_TOP, STANDARD, STRATEGIES, WEB, Ornament, Pitch, periodic_layers, strip
from render_kutastambha_v10_3 import BACK, INK, LINE, MUTED, PAPER, font, project, render, title
from review_v10_3_quadrant import schedule, write_csv
from study_v10_3b_kutastambhas import native_mesh
from study_v10_4_gavaksha import save_json

ROOT = Path(__file__).resolve().parents[1]
GENERATED = ROOT / "viewer/generated"
PREFIX = "v10.4c-"
EPS = 3e-5  # Archive GLBs store coordinates as float32.
FRONT = (1., 0., 0.)
OBLIQUE = (1., .47, .12)
FRONT_LIGHT_FRAME = tm.transformations.rotation_matrix(np.pi / 2, (0, 0, 1))
POSE = T @ tm.transformations.rotation_matrix(-np.pi / 2, (0, 0, 1))
LABELS = {"constant": "Constant pitch", "diminishing": "Width-proportional pitch"}
PALETTE = {"constant": "#466984", "diminishing": "#ac623c"}


class Context:
    """Unmodified reference geometry from a single v10.3 archive."""

    def __init__(self, archive, elevation, quarter=0):
        self.elevation = elevation
        to_east = tm.transformations.rotation_matrix(-quarter * np.pi / 2, (0, 0, 1))

        def in_face_frame(node):
            return native_mesh(archive, node).apply_transform(to_east)

        self.spine_mesh = in_face_frame(f"lata_spine_{quarter}")
        self.rail_meshes = {f"{side}_{rail}": in_face_frame(f"lata_rail_{side}_{rail}_{quarter}")
                            for side in (-1, 1) for rail in range(3)}
        self.maha_meshes = {name: in_face_frame(name) for name in archive.graph.nodes_geometry
                            if name.startswith("mahanasi_") and name.endswith(f"_{quarter}")}
        self.vedi_mesh = in_face_frame("crown_vedi_skandha")
        self.maha = Slice(self.maha_meshes[f"mahanasi_seat_{quarter}"])
        self.vedi = Slice(self.vedi_mesh)
        self.spine = Slice(self.spine_mesh)
        self.rails = {name: Slice(mesh) for name, mesh in self.rail_meshes.items()}
        self.neighbours = []
        self.other_neighbours = []
        for name in archive.graph.nodes_geometry:
            if not name.startswith("kutastambha_"):
                continue
            pose, key = archive.graph[name]
            bounds = archive.geometry[key].bounds
            corners = tm.bounds.corners(bounds)
            # T is known; using the exact world-space envelope establishes a
            # lower bound for objects kept out of the triangle-cut candidates.
            world = tm.transform_points(corners, to_east @ Ti @ pose)
            lo, hi = world.min(axis=0), world.max(axis=0)
            plan = box(lo[0], lo[1], hi[0], hi[1])
            row = (name, lo[2], hi[2], plan)
            if hi[0] > 0 and lo[1] < 7.2 and hi[1] > -7.2:
                self.neighbours.append((*row, Slice(in_face_frame(name))))
            else:
                self.other_neighbours.append(row)
        assert self.neighbours and self.other_neighbours

    def supports(self, z):
        spine = self.spine.footprint(z)
        rails = {name: mesh.footprint(z) for name, mesh in self.rails.items()}
        return spine, rails

    def conservative_clearance(self, exposed, core, z):
        values = []
        for name, low, high, bounds in self.other_neighbours:
            if low < z < high:
                values.append((exposed.distance(bounds), name, "archive bounding box"))
        for name, low, high, bounds, mesh in self.neighbours:
            if low < z < high:
                bound = exposed.distance(bounds)
                if values and bound >= min(item[0] for item in values):
                    continue
                segments = mesh.segments(z)
                if not len(segments):
                    continue
                shrine = MultiPoint(segments.reshape(-1, 2)).convex_hull.difference(core)
                if not shrine.is_empty:
                    values.append((exposed.distance(shrine), name, "exposed hull of actual triangles"))
        if not values:
            raise ValueError(f"No retained kūṭastambha section at {z:.5f} m")
        return min(values)

    def components(self, bounds):
        low, high = bounds
        core = {"retained_lata_spine": self.spine_mesh, **{f"retained_rail_{name}": mesh for name, mesh in self.rail_meshes.items()}}
        if low < MAHA_TOP:
            core.update(self.maha_meshes)
        if high >= self.elevation.tower_top:
            core["retained_vedi_lip"] = clip(self.vedi_mesh, (self.elevation.tower_top - .02, self.elevation.tower_top + .48), crop=True)
        return {name: clipping for name, mesh in core.items() if (clipping := clip(mesh, (low, high))).faces.size}


def clip(mesh, bounds, *, crop=False):
    low, high = bounds
    planes = [((0, 0, low), (0, 0, 1)), ((0, 0, high), (0, 0, -1))]
    if crop:
        planes.extend((((0, -1.69, 0), (0, 1, 0)), ((0, 1.69, 0), (0, -1, 0)),
                       ((.80 * mesh.bounds[1, 0], 0, 0), (1, 0, 0))))
    color = np.median(mesh.visual.face_colors, axis=0).astype(np.uint8)
    for origin, normal in planes:
        if not len(mesh.faces):
            break
        mesh = mesh.slice_plane(origin, normal)
    if len(mesh.faces):
        mesh.visual.face_colors = color
    return mesh


def validate_mesh(mesh, panel, radius, elevation):
    assert mesh.is_volume and mesh.is_watertight and mesh.body_count == 1
    assert mesh.is_winding_consistent and np.isfinite(mesh.vertices).all() and mesh.area_faces.min() > 1e-14
    face = radius * elevation.taper(panel.z)
    datum_delta = (panel.datum - face) / elevation.taper(panel.z)
    assert np.allclose(mesh.bounds[:, 2], panel.z[[0, -1]]) and np.all(np.diff(panel.tangential, axis=1) < 0)
    assert np.all(panel.front > panel.back[:, None]) and np.max(datum_delta) <= .015 + 1e-9
    front_count = 2 * (len(panel.z) - 1) * (panel.front.shape[1] - 1)
    assert np.min(mesh.face_normals[:front_count, 0]) > 0
    row = len(panel.z) // 2
    test_plane = (panel.z[row] + panel.z[row + 1]) / 2
    direct = Slice(mesh).footprint(test_plane)
    difference = direct.symmetric_difference(panel.footprint(test_plane)).area
    assert difference < 1e-6
    return {"triangles": len(mesh.faces), "watertight_stone_shells": 1, "volume_m3": float(mesh.volume),
            "direct_triangle_section_difference_m2": float(difference),
            "native_bounds_xyz_m": mesh.bounds.round(8).tolist(), "front_normals_outward": True}


def repeat_rows(label, pitch, panel):
    rows = []
    levels = pitch.height(np.arange(pitch.repeats + 1) * REPEAT)
    for k, (lo, hi) in enumerate(zip(levels[:-1], levels[1:], strict=True), 1):
        mid = (lo + hi) / 2
        unit = np.interp(mid, panel.z, panel.unit)
        field = (panel.z >= lo - EPS) & (panel.z <= hi + EPS)
        depth = panel.front[field] - panel.datum[field, None]
        rows.append({"hypothesis": label, "strategy": pitch.strategy, "repeat": k,
                     "base_m": lo, "top_m": hi, "width_m": MOTIF_WIDTH * unit, "height_m": hi-lo,
                     "width_over_height": MOTIF_WIDTH * unit / (hi-lo), "peak_projection_m": float(depth.max()),
                     "peak_projection_u": float(np.max(depth / panel.unit[field, None]))})
    return rows


def check_sections(pitch, panel, context, base, tiers, fine_bounds):
    ends = np.array([tier.bottom for tier in tiers] + [context.elevation.tower_top])
    repeats = pitch.height(np.arange(1, pitch.repeats) * REPEAT)
    transitions = np.r_[ends[1:-1], repeats, pitch.bottom, pitch.top, MAHA_TOP]
    heights = np.unique(np.r_[np.linspace(panel.z[0] + EPS, panel.z[-1] - EPS, 157),
                              np.linspace(panel.z[0] + EPS, MAHA_TOP - EPS, 9),
                              np.linspace(MAHA_TOP + EPS, fine_bounds[0][1], 25),
                              np.linspace(fine_bounds[1][0], panel.z[-1] - EPS, 25), transitions-EPS, transitions+EPS])
    records = []
    for z in heights:
        if not panel.z[0] < z < panel.z[-1]:
            continue
        t = context.elevation.taper(z)
        core = affinity.scale(base, t, t, origin=(0, 0))
        section = panel.footprint(z)
        spine, rails = context.supports(z)
        supported = section.intersection(spine).area
        rail_left, rail_right = (section.intersection(rails[name]).area for name in ("-1_0", "1_0"))
        carriage = spine.intersection(core).area
        assert section.is_valid and min(supported, rail_left, rail_right, carriage) > 0, (pitch.strategy,z,supported, rail_left, rail_right, carriage)
        retained = union_all([spine, *rails.values()])
        exposed = section.union(retained).difference(core)
        gap, neighbour, method = context.conservative_clearance(exposed, core, z)
        assert gap > EPS
        maha_contact = section.intersection(context.maha.footprint(z)).area if z < MAHA_TOP else None
        if maha_contact is not None:
            assert maha_contact > 0
        records.append({"elevation_m": z, "bhumi": int(np.searchsorted(ends, z) + 1),
                        "phase_u": float(pitch.at(z)), "panel_spine_intersection_m2": supported,
                        "left_inner_rail_intersection_m2": rail_left, "right_inner_rail_intersection_m2": rail_right,
                        "spine_core_intersection_m2": carriage, "shrine_gap_bound_m": gap, "limiting_shrine": neighbour,
                        "shrine_section_method": method, "mahanasi_seat_intersection_m2": maha_contact})
    return records


def check_seams_and_interfaces(pitch, panel, context, tiers, ornament):
    total = pitch.repeats * REPEAT
    repeats = pitch.height(np.arange(REPEAT, total, REPEAT))
    tier_joints = [tier.bottom for tier in tiers if panel.z[0] < tier.bottom < panel.z[-1]]
    checks = []
    for name, levels in (("phase wrap", repeats), ("tier joint", tier_joints)):
        for z in levels:
            lo, hi = panel.front_at(z - EPS, np.linspace(-.62, .62, 59)), panel.front_at(z + EPS, np.linspace(-.62, .62, 59))
            assert pitch.at(z - EPS) <= pitch.at(z + EPS) and np.max(abs(hi-lo)) < .001
            checks.append({"type": name, "elevation_m": z, "phase_u": float(pitch.at(z)),
                           "max_radial_change_over_60um_m": float(np.max(abs(hi-lo))),
                           "mesh_offset_to_nearest_row_m": float(np.min(abs(panel.z-z)))})
    landing = context.vedi.footprint(panel.z[-1] + EPS)
    lower = panel.footprint(panel.z[-1])
    offset = abs(context.vedi_mesh.bounds[0, 2] - panel.z[-1])
    assert not landing.is_empty and offset < EPS and lower.difference(landing).area < 1e-7
    maha = context.maha.footprint(MAHA_TOP - EPS)
    foot = panel.footprint(MAHA_TOP - EPS)
    # The undecorated foot fits fully behind the preserved mahānāsī seat.
    assert foot.difference(maha).area < 1e-7
    return checks, {"mahanasi_overlap_height_m": MAHA_TOP - panel.z[0], "panel_at_mahanasi_head_uncovered_m2": float(foot.difference(maha).area),
                    "vedi_panel_uncovered_m2": float(lower.difference(landing).area), "vedi_cap_elevation_error_m": float(offset),
                    "vedi_contact_m2": float(lower.intersection(landing).area),
                    "period_edge_delta_after_weld_u": float(np.max(abs(ornament.relief[0] - ornament.relief[-1])))}


def compare_sampling(reference, candidate, bounds):
    errors = []
    for z in np.linspace(*bounds, 111):
        edge = -reference.footprint(z).bounds[1] * .998
        across = np.linspace(-edge, edge, 179)
        errors.extend(candidate.front_at(z, across) - reference.front_at(z, across))
    errors = np.asarray(errors)
    return {"samples": len(errors), "rms_radial_error_m": float(np.sqrt(np.mean(errors**2))),
            "p95_absolute_radial_error_m": float(np.percentile(abs(errors), 95)), "max_absolute_radial_error_m": float(max(abs(errors)))}


def export_panel(path, mesh, existing):
    scene = tm.Scene()
    scene.add_geometry(mesh, node_name="proposed_cardinal_lata_relief", geom_name="proposed_cardinal_lata_relief", transform=POSE)
    for name, part in existing.items():
        scene.add_geometry(part, node_name=name, geom_name=name, transform=POSE)
    scene.export(path)
    decoded = tm.load(path, force="scene", process=False)
    pose, key = decoded.graph["proposed_cardinal_lata_relief"]
    probe = decoded.geometry[key]
    assert np.allclose(pose, POSE) and np.allclose(probe.bounds, mesh.bounds, atol=EPS, rtol=0)
    assert probe.is_watertight and probe.is_winding_consistent and len(probe.faces) == len(mesh.faces)
    return path.stat().st_size


def display_mesh(mesh, parts, panel):
    # Render only the forward portion of the spine. The exports and section
    # calculations use the retained reference backing in full depth.
    low, high = panel.z[[0, -1]]
    front_lo = panel.front_at(low, [0.])[0]
    front_hi = panel.front_at(high, [0.])[0]
    slope = (front_hi - front_lo) / (high - low)
    origin = (front_lo - 1.03, 0., low)
    normal = (1., 0., -slope)
    pruned = []
    for source in [mesh, *parts.values()]:
        crop = source.slice_plane(origin, normal)
        if len(crop.faces):
            crop.visual.face_colors = np.median(source.visual.face_colors, axis=0).astype(np.uint8)
            pruned.append(crop)
    return tm.util.concatenate(pruned)


def east_render(mesh, direction, size, scale, origin):
    # Rotate both model and view into the light frame used by the review renderer.
    turn = mesh.copy()
    turn.apply_transform(FRONT_LIGHT_FRAME)
    return render(turn, FRONT_LIGHT_FRAME[:3, :3] @ direction, size, scale, origin)


def matched_details(path, label, models, extents):
    w, h = 404, 438
    page = Image.new("RGB", (4*w + 132, 1102), PAPER)
    draw = ImageDraw.Draw(page)
    title(draw, f"{label} · lower and upper latā", "East face · matched orthographic views · retained neck and lip · backing cropped in the renders")
    for row, (zone, limits) in enumerate(zip(("Lower · mahānāsī junction", "Upper · vedī approach"), extents, strict=True)):
        y = 172 + row * 476
        for col, (key, angle) in enumerate((k, view) for k in STRATEGIES for view in (FRONT, OBLIQUE)):
            x = 48 + col * (w + 13)
            draw.rectangle((x, y, x + w - 1, y + h - 1), fill=BACK, outline=LINE)
            mesh = models[key][row]
            sibling = models[STRATEGIES[1 - STRATEGIES.index(key)]][row]
            pts = np.vstack((project(mesh, angle)[0], project(sibling, angle)[0]))[:, :2]
            origin = (pts.min(axis=0) + pts.max(axis=0)) / 2
            view_scale = min((w - 18) / np.ptp(pts[:, 0]), (h - 52) / np.ptp(pts[:, 1]))
            page.paste(east_render(mesh, angle, (w - 2, h - 30), view_scale, origin), (x + 1, y + 29))
            view = "front" if angle == FRONT else "oblique"
            draw.text((x + 12, y + 9), f"{LABELS[key]} · {view}", font=font(15), fill=INK)
        draw.text((50, y - 30), f"{zone}  ·  z {limits[0]:.2f}–{limits[1]:.2f} m", font=font(19, serif=True), fill=INK)
    page.save(path, optimize=True)


def full_length(path, models):
    w, h = 172, 985
    page = Image.new("RGB", (12*w + 120, 1136), PAPER)
    draw = ImageDraw.Draw(page)
    title(draw, "Full-length east cardinal latā", "One face for each hypothesis and pitch strategy · same metre scale across both views")
    for i, (label, styles) in enumerate(models.items()):
        left = 53 + i * (4*w + 15)
        draw.text((left + 3, 126), label, font=font(23, serif=True), fill=INK)
        for col, (key, angle) in enumerate((k, view) for k in STRATEGIES for view in (FRONT, OBLIQUE)):
            x = left + col * w
            y = 159
            draw.rectangle((x, y, x + w - 3, y + h - 22), fill=BACK, outline=LINE)
            mesh = styles[key]
            pts = project(mesh, angle)[0][:, :2]
            origin = ((pts[:, 0].min() + pts[:, 0].max()) / 2, pts[:, 1].min() + ((h-61)/2-31)/18)
            page.paste(east_render(mesh, angle, (w-5, h-61), 18.0, origin), (x+1, y+33))
            draw.text((x + 10, y + 7), f"{'Constant' if key == 'constant' else 'Diminishing'} · {'front' if angle == FRONT else 'oblique'}",
                      font=font(13), fill=INK)
    page.save(path, optimize=True)


def fill_polygon(ax, geometry, fill, alpha=1., edge=None):
    if geometry.geom_type == "Polygon" and not geometry.is_empty:
        x, y = geometry.exterior.xy
        ax.fill(x, y, color=fill, alpha=alpha, ec=edge, lw=1)
    elif hasattr(geometry, "geoms"):
        for part in geometry.geoms:
            fill_polygon(ax, part, fill, alpha, edge)


def section_plate(path, label, context, panels, extents):
    fig, axes = plt.subplots(2, 2, figsize=(13.1, 8.1), layout="constrained", facecolor=PAPER)
    fig.suptitle(f"{label} · archived spine and prototype sections", fontsize=20, color=INK)
    for row, ((low, high), horizon, zone) in enumerate(zip(extents, (MAHA_TOP - .11, context.elevation.tower_top - .79), ("Lower", "Upper"), strict=True)):
        ax, upright = axes[row]
        spine, rails = context.supports(horizon)
        datum = spine.bounds[2]
        for a in (ax, upright):
            a.set_facecolor(np.array(BACK)/255)
            a.grid(alpha=.2)
        if row == 0:
            fill_polygon(ax, context.maha.footprint(horizon), "#d1b89c")
        fill_polygon(ax, spine, "#dfcdb4")
        for shape in rails.values():
            fill_polygon(ax, shape, "#ba9b76")
        grid = np.linspace(low + EPS, high - EPS, 410)
        radii = np.array([context.spine.footprint(z).bounds[2] for z in grid])
        for name, panel in panels.items():
            outline = panel.footprint(horizon)
            ax.plot(*outline.exterior.xy, color=PALETTE[name], lw=1.35)
            surface = np.array([panel.front_at(z, [.14])[0] for z in grid])
            upright.plot(100*(surface - radii), grid, lw=1.35, c=PALETTE[name], label=LABELS[name])
        upright.axvline(0, color="#81694e", lw=1, ls="--", label="Retained spine face")
        if row == 0:
            upright.axhline(MAHA_TOP, c="#8e7158", ls=":", label="Mahānāsī top")
        else:
            upright.axhline(context.elevation.tower_top, c="#8e7158", ls=":", label="Vedī underside")
        ax.set(xlim=(datum-.75, datum+.40), ylim=(-2.48, 2.48), title=f"{zone} horizontal cut at z = {horizon:.3f} m",
               xlabel="Radial x (m)", ylabel="Across face y (m)")
        upright.set(title=f"{zone} vertical cut at y = 0.14 m", xlabel="Offset from the spine face (cm)", ylabel="Elevation z (m)")
    legend = {}
    for upright in axes[:, 1]:
        handles, labels = upright.get_legend_handles_labels()
        legend.update(zip(labels, handles, strict=True))
    fig.get_layout_engine().set(rect=(0, .056, 1, .944))
    fig.legend(legend.values(), legend.keys(), loc="lower center", ncol=5, frameon=False, fontsize=9)
    fig.savefig(path, dpi=151)
    plt.close(fig)


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--archives", type=Path, default=GENERATED)
    args.add_argument("--output", type=Path, default=GENERATED / "v10.4c-review")
    args.add_argument("--figures", type=Path, default=ROOT / "docs/figures")
    args.add_argument("--checks", type=Path, default=ROOT / "geometry/verification/v10.4c-review")
    ns = args.parse_args()
    web = ns.output / "web-source"
    for path in (ns.output, web, ns.figures, ns.checks):
        path.mkdir(parents=True, exist_ok=True)
    base = inputs()[2].buffer(-1.04, join_style=2, mitre_limit=2)
    radius = rad(base, np.array([1., 0.]))
    layers = periodic_layers()
    ornaments = [Ornament(n, layers) for n in (STANDARD, DETAIL, WEB)]
    report, full, motifs = {}, {}, []
    for spec in PARAMETERS["hypotheses"]:
        suffix = spec["id"].rsplit("-", 1)[1]
        label = suffix.upper()
        elevation = Elevation(spec["bhumis"], spec["diminution"], spec["vedi"])
        archive = tm.load(ns.archives / f"bijamandal_v10_3-{suffix}.glb", force="scene")
        assert np.isclose(archive.extents[1], elevation.height, atol=EPS, rtol=0)
        context = Context(archive, elevation)
        del archive
        tiers = schedule(elevation)
        tier_planes = [tier.bottom for tier in tiers]
        pitches = {strategy: Pitch.for_elevation(elevation, strategy) for strategy in STRATEGIES}
        bounds = ((LATA_BOTTOM, max(pitch.height(11.2) for pitch in pitches.values())),
                  (min(pitch.height(pitch.repeats*REPEAT - 11.2) for pitch in pitches.values()), elevation.tower_top))
        full[label], detail, panels = {}, {}, {}
        for strategy, pitch in pitches.items():
            key = f"{suffix}-{strategy}"
            panel, high_res, web_field = ornaments
            standard = strip(elevation, pitch, radius, panel, tier_planes)
            coarse = strip(elevation, pitch, radius, web_field, tier_planes)
            models = {}
            detail[strategy] = []
            existing = context.components((LATA_BOTTOM, elevation.tower_top))
            for name, source, destination in (("standard", standard, ns.output / f"{key}.glb"),
                                               ("web_source", coarse, web / f"{key}.glb")):
                mesh = source.mesh()
                models[name] = validate_mesh(mesh, source, radius, elevation)
                models[name]["glb_bytes"] = export_panel(destination, mesh, existing)
                if name == "web_source":
                    # At full-length scale this mesh also keeps the plates quick to render.
                    full[label][strategy] = tm.util.concatenate((mesh, context.spine_mesh, *context.rail_meshes.values()))
            for zone, limits in zip(("lower", "upper"), bounds, strict=True):
                fine = strip(elevation, pitch, radius, high_res, tier_planes, limits)
                mesh = fine.mesh()
                models[zone] = validate_mesh(mesh, fine, radius, elevation)
                scenery = context.components((limits[0] - (.83 if zone == "lower" else .04), limits[1] + (.09 if zone == "lower" else .27)))
                models[zone]["glb_bytes"] = export_panel(ns.output / f"{key}-{zone}-detail.glb", mesh, scenery)
                models[zone]["standard_vs_detail"] = compare_sampling(fine, standard, limits)
                models[zone]["web_vs_detail"] = compare_sampling(fine, coarse, limits)
                detail[strategy].append(display_mesh(mesh, scenery, fine))
            panels[strategy] = standard
            records = check_sections(pitch, standard, context, base, tiers, bounds)
            web_checks = check_sections(pitch, coarse, context, base, tiers, bounds)
            joints, ends = check_seams_and_interfaces(pitch, standard, context, tiers, panel)
            _, web_ends = check_seams_and_interfaces(pitch, coarse, context, tiers, web_field)
            write_csv(ns.checks / f"{key}-sections.csv", records)
            write_csv(ns.checks / f"{key}-continuity.csv", joints)
            motifs.extend(repeat_rows(label, pitch, standard))
            report[key] = {"retained_temple_height_m": elevation.height, "tier_boundaries_m": [*tier_planes, elevation.tower_top],
                           "ornamental_span_m": [pitch.bottom, pitch.top], "repeats": pitch.repeats,
                           "sampled_sections_per_resolution": len(records), "measured_strips": models,
                           "period_before_edge_matching_max_delta_u": panel.period_edge_delta_u,
                           "minimum_spine_attachment_m2": min(r["panel_spine_intersection_m2"] for r in records),
                           "minimum_rail_attachment_m2": min(min(r["left_inner_rail_intersection_m2"], r["right_inner_rail_intersection_m2"]) for r in records),
                           "minimum_shrine_gap_bound_m": min(r["shrine_gap_bound_m"] for r in records),
                           "minimum_web_shrine_gap_bound_m": min(r["shrine_gap_bound_m"] for r in web_checks),
                           "minimum_web_rail_attachment_m2": min(min(r["left_inner_rail_intersection_m2"], r["right_inner_rail_intersection_m2"]) for r in web_checks),
                           "minimum_mahanasi_contact_m2": min(r["mahanasi_seat_intersection_m2"] for r in records if r["mahanasi_seat_intersection_m2"] is not None),
                           "maximum_phase_or_tier_radial_delta_m": max(r["max_radial_change_over_60um_m"] for r in joints),
                           "interfaces": ends, "web_interfaces": web_ends}
            print(f"{key} · validated {len(records)} sections at two resolutions", flush=True)
        matched_details(ns.figures / f"{PREFIX}{suffix}-details.png", label, detail, bounds)
        section_plate(ns.figures / f"{PREFIX}{suffix}-sections.png", label, context, panels, bounds)
    full_length(ns.figures / f"{PREFIX}full-length.png", full)
    write_csv(ns.checks / "local-repeats.csv", motifs)
    save_json(ns.checks / "prototype-checks.json", report)


if __name__ == "__main__":
    main()
