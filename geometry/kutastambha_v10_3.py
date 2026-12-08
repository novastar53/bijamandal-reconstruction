"""Procedural Bhūmija aedicules for the v10.3 review. Local +Y faces out, +Z is up."""

from dataclasses import dataclass

import numpy as np
import shapely
import trimesh
from shapely.affinity import scale, translate
from shapely.geometry import Polygon
from shapely.ops import polygonize, unary_union

from bijamandal_v9_4_first_bhumi import caploft
from bijamandal_v10_0_access import extrude
from mahanasi_v1 import onion, opening

STONE = (179, 141, 108)
LIGHT = (194, 155, 117)
SHADOW = (127, 92, 67)
ACCENT = (166, 126, 94)

# Tangential width and radial depth are independent. The simpler subsidiary plan
# has a broad rear seat and one shallow projection on its visible face.
PRINCIPAL_PLAN = Polygon([
    (-.31, -.50), (.31, -.50), (.31, -.38), (.50, -.38), (.50, .35),
    (.34, .35), (.34, .43), (.20, .43), (.20, .50), (-.20, .50),
    (-.20, .43), (-.34, .43), (-.34, .35), (-.50, .35), (-.50, -.38), (-.31, -.38),
])
NANDI_PLAN = Polygon([
    (-.50, -.50), (.50, -.50), (.50, .23), (.38, .37), (.24, .37),
    (.24, .50), (-.24, .50), (-.24, .37), (-.38, .37), (-.50, .23),
])
SEAT_PLAN = Polygon([
    (-.38, -.50), (.38, -.50), (.50, -.38), (.50, .38),
    (.38, .50), (-.38, .50), (-.50, .38), (-.50, -.38),
])


@dataclass(frozen=True)
class Profile:
    foot: float
    shaft: float
    capital: float
    shaft_width: float
    shaft_depth: float
    capitals: float
    roof_plates: tuple[float, ...]
    pavilion_count: int
    arch_width: float

    @property
    def roof_start(self):
        return self.foot + self.shaft + self.capital


PRINCIPAL = Profile(.07, .35, .08, .57, .64, .92, (1, .79, .60), 2, .19)
NANDI = Profile(.10, .30, .07, .64, .72, .85, (1, .68), 1, .25)


class Slice:
    """Horizontal intersections of the actual stone triangles."""

    def __init__(self, mesh):
        self.triangles = mesh.triangles
        self.bottom = self.triangles[:, :, 2].min(axis=1)
        self.top = self.triangles[:, :, 2].max(axis=1)

    def segments(self, z):
        faces = self.triangles[(self.bottom < z) & (self.top > z)]
        if not len(faces):
            return np.empty((0, 2, 2))
        edges = np.roll(faces, -1, axis=1)
        mask = (faces[:, :, 2] < z) != (edges[:, :, 2] < z)
        starts, ends = faces[mask], edges[mask]
        fraction = (z - starts[:, 2]) / (ends[:, 2] - starts[:, 2])
        return (starts[:, :2] + (ends[:, :2] - starts[:, :2]) * fraction[:, None]).reshape(-1, 2, 2)

    def footprint(self, z):
        return section_footprint(self.segments(z))


def section_footprint(segments):
    return unary_union(list(polygonize(shapely.linestrings(segments.round(9)))))


def loft_shape(plan, courses, color=STONE, center=(0, 0)):
    xy = np.asarray(plan.exterior.coords)[:-1]
    rings = [xy * [width, depth] + center for z, width, depth in courses]
    return caploft(rings, [z for z, _, _ in courses], color)


def radial_profile(width, depth, ribs=0):
    angles = np.linspace(0, 2 * np.pi, 48, endpoint=False)
    r = 1 + .075 * np.cos(ribs * angles) if ribs else np.ones(len(angles))
    return Polygon(np.c_[np.cos(angles) * r * width / 2, np.sin(angles) * r * depth / 2])


def gavaksha(parts, key, x, z, width, height, back, front):
    """A closed relief arch with an inset unfigured field in the elevation plane."""
    if front <= back:
        raise ValueError("A gavākṣa must have positive relief depth.")
    outer = onion()
    hole = opening().intersection(outer.buffer(-.035))
    ring = outer.difference(hole)
    # The mahanasi source profile is approximately .82 wide by .65 high.
    def in_position(outline):
        return translate(scale(outline, width / .82, height / .70, origin=(0, 0)),
                         xoff=x, yoff=z)

    # Build in the front elevation plane, then exchange the height and depth axes.
    matrix = np.eye(4)
    matrix[[1, 2], :3] = matrix[[2, 1], :3]
    for suffix, outline, end, color in [
        ("field", outer, back + .30 * (front - back), SHADOW),
        ("moulding", ring, front, LIGHT),
    ]:
        meshes = extrude(in_position(outline), back, end, color)
        parts[f"{key}_{suffix}"] = trimesh.util.concatenate(meshes)
        parts[f"{key}_{suffix}"].apply_transform(matrix)


def build_shrine(kind, *, height=1., width=None, depth=None, bottom_seat=None, top_seat=None):
    """Return distinct closed stone parts and top/bottom seats in local dimensions.

    Width and depth set the eaves envelope. Seat sizes are pairs of actual
    dimensions so a new tier can preserve the shared bearing independently of
    the main shrine dimensions. Internal parts overlap at mortar beds.
    """
    if kind == "principal":
        profile, plan, default_width, default_depth = PRINCIPAL, PRINCIPAL_PLAN, .49, .43
    elif kind == "nandi":
        profile, plan, default_width, default_depth = NANDI, NANDI_PLAN, .29, .31
    else:
        raise ValueError("kind must be 'principal' or 'nandi'")
    width = height * default_width if width is None else width
    depth = height * default_depth if depth is None else depth
    if not np.isfinite([height, width, depth]).all() or min(height, width, depth) <= 0:
        raise ValueError("height, width and depth must be finite and positive")
    lower = np.asarray(bottom_seat if bottom_seat is not None else (.30 * width, .33 * depth))
    upper = np.asarray(top_seat if top_seat is not None else (.30 * width, .33 * depth))
    dimensions = np.array([width, depth])
    lower, upper = lower / dimensions, upper / dimensions
    if np.min([lower, upper]) <= 0 or np.max([lower, upper]) > .7:
        raise ValueError("each bearing must fit inside its mouldings")

    foot = profile.foot
    cap_bottom = foot + profile.shaft
    roof = profile.roof_start
    shaft_w, shaft_d = profile.shaft_width, profile.shaft_depth
    parts = {
        "lower_bearing": loft_shape(SEAT_PLAN, [(0, *lower), (.018, *lower), (.026, .67, .70)]),
        "plinth_mouldings": loft_shape(plan, [
            (.023, .63, .66), (.026, .76, .78), (.035, .76, .78),
            (.042, .68, .71), (.047, .66, .70),
            (foot - .008, shaft_w + .075, shaft_d + .06),
            (foot + .002, shaft_w + .05, shaft_d + .05),
        ], ACCENT),
        "shaft": loft_shape(plan, [
            (foot - .002, shaft_w + .02, shaft_d + .02),
            (foot + .023, shaft_w, shaft_d),
            (cap_bottom - .018, shaft_w * .91, shaft_d * .92),
            (cap_bottom + .002, shaft_w * .96, shaft_d * .96),
        ]),
        "capital": loft_shape(plan, [
            (cap_bottom - .002, shaft_w * .94, shaft_d * .94),
            (cap_bottom + .010, shaft_w + .06, shaft_d + .04),
            (roof - .054, shaft_w + .06, shaft_d + .04),
            (roof - .041, shaft_w + .12, shaft_d + .08),
            (roof - .028, profile.capitals - .09, profile.capitals - .06),
            (roof - .022, profile.capitals, profile.capitals),
            (roof - .006, profile.capitals, profile.capitals),
            (roof + .003, profile.capitals - .035, profile.capitals - .035),
        ], LIGHT),
    }
    gavaksha(parts, "shaft_blind_gavaksha", 0, foot + .09, profile.arch_width * 1.3,
             profile.shaft * .56, shaft_d * .44, shaft_d * .54)
    if kind == "principal":
        for side in (-1, 1):
            label = "left" if side < 0 else "right"
            parts[f"{label}_shaft_pilaster"] = loft_shape(SEAT_PLAN, [
                (foot + .034, .087, .095), (foot + .060, .060, .070),
                (cap_bottom - .054, .050, .060), (cap_bottom - .037, .079, .082),
                (cap_bottom - .025, .091, .091),
            ], LIGHT, (side * .124, shaft_d * .405))

    # Each roof storey has a horizontal eave, a sloping tiled shoulder and a
    # short recessed register, with progressively smaller rectilinear plans.
    steps = np.linspace(roof - .002, .902, len(profile.roof_plates) + 1)
    for i, (size, low, high) in enumerate(zip(profile.roof_plates, steps[:-1], steps[1:])):
        pitch = high - low
        lands = size * (.83 if kind == "principal" else .79)
        label = f"roof_{i + 1}"
        parts[label] = loft_shape(plan, [
            (low, size * .86, size * .88), (low + .09 * pitch, size, size),
            (low + .20 * pitch, size, size), (low + .33 * pitch, size * .96, size * .99),
            (low + .48 * pitch, lands, lands), (low + .81 * pitch, lands * .95, lands * .97),
            (high + .002, lands * .94, lands * .96),
        ], LIGHT if i == 0 else STONE)
        z = low + pitch * .36
        gavaksha(parts, f"{label}_gavaksha", 0, z, size * profile.arch_width, pitch * .46,
                 lands * .449, lands * .559)
        if profile.pavilion_count == 2:
            for side in (-1, 1):
                pavilion_width = size * .23
                pos = (side * size * .223, lands * .357)
                p = f"{label}_{'left' if side < 0 else 'right'}_pavilion"
                parts[p] = loft_shape(SEAT_PLAN, [
                    (z, pavilion_width * .81, pavilion_width * .72),
                    (z + pitch * .10, pavilion_width, pavilion_width * .86),
                    (z + pitch * .20, pavilion_width * .80, pavilion_width * .72),
                    (z + pitch * .33, pavilion_width * .81, pavilion_width * .70),
                    (z + pitch * .40, pavilion_width * .96, pavilion_width * .84),
                    (z + pitch * .54, pavilion_width * .58, pavilion_width * .52),
                    (z + pitch * .59, pavilion_width * .36, pavilion_width * .34),
                ], ACCENT, pos)
        else:
            pavilion_width = size * .39
            pos = (0, lands * .357)
            parts[f"{label}_pavilion_eave"] = loft_shape(SEAT_PLAN, [
                (z + pitch * .45, pavilion_width * .82, size * .19),
                (z + pitch * .50, pavilion_width, size * .20),
                (z + pitch * .62, pavilion_width * .84, size * .17),
                (z + pitch * .64, pavilion_width * .62, size * .15),
            ], ACCENT, pos)

    neck = radial_profile(.66, .68)
    amalaka = radial_profile(.62, .64, ribs=12 if kind == "principal" else 8)
    crown_w, crown_d = max(.43, upper[0] * 1.10), max(.43, upper[1] * 1.10)
    parts["roof_neck"] = loft_shape(neck, [(.894, .66, .66), (.912, .72, .72),
                                           (.927, .69, .69), (.937, .76, .76)])
    parts["ribbed_crest"] = loft_shape(amalaka, [
        (.932, .68, .68), (.940, .86, .86), (.951, .96, .96),
        (.960, .91, .91), (.970, .72, .72),
    ], LIGHT)
    parts["upper_bearing"] = loft_shape(SEAT_PLAN, [
        (.965, crown_w, crown_d), (.978, max(.34, upper[0]), max(.35, upper[1])),
        (.988, *upper), (1., *upper),
    ], ACCENT)

    for mesh in parts.values():
        mesh.apply_scale([width, depth, height])
    return parts
