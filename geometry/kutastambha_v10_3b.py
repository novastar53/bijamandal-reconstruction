"""Curved kūṭa and emergent nandī for the v10.3b review. +Y faces out."""

import numpy as np
from scipy.interpolate import PchipInterpolator
from shapely.affinity import scale, translate
from shapely.geometry import Point, Polygon
from trimesh.util import concatenate

from bijamandal_v10_0_access import extrude
from kutastambha_v10_3 import (
    ACCENT, LIGHT, NANDI, PRINCIPAL, PRINCIPAL_PLAN, SEAT_PLAN, build_shrine, loft_shape,
)
from mahanasi_v1 import onion, opening

# Retains the buried rear seat. Above it the offsets advance across the front
# shoulders rather than concentrating all the exposed width in a central nose.
EMERGENT_PLAN = Polygon([
    (-.50, -.50), (.50, -.50), (.50, .20), (.47, .38), (.35, .48),
    (.22, .55), (-.22, .55), (-.35, .48), (-.47, .38), (-.50, .20),
])

PRINCIPAL_CURVE = PchipInterpolator(
    [0, .07, .15, .30, .48, .66, .84, 1],
    [[.89, .92], [1, 1], [.99, 1], [.935, .95], [.82, .85],
     [.66, .70], [.49, .56], [.395, .46]],
)
NANDI_CURVE = PchipInterpolator(
    [0, .10, .23, .43, .64, .84, 1],
    [[.81, .84], [1, .99], [.98, 1], [.88, .99], [.68, .85],
     [.49, .66], [.37, .47]],
)

SHADE = (122, 85, 60)
ARCH = (181, 130, 88)
BODY = (177, 134, 99)
STUDY_HEIGHT = 1.0


def stone_outline(outline, back, front, color):
    """Extrude a front-elevation outline into a closed relief facing +Y."""
    mesh = concatenate(extrude(outline, back, front, color))
    change = np.eye(4)
    change[[1, 2]] = change[[2, 1]]
    mesh.apply_transform(change)
    return mesh


def carved_gable(parts, name, *, x, z, width, height, wall, projection, ears=False):
    """Recessed blind field with a deep surround and a separate raised roll."""
    silhouette = onion()
    eye = opening().intersection(silhouette.buffer(-.039))
    rim = eye.buffer(.032).difference(eye).intersection(silhouette)
    hood = silhouette.difference(eye)
    if ears:
        ears_profile = Polygon([
            (.24, .12), (.48, .095), (.43, .177), (.335, .22),
            (.41, .30), (.32, .303), (.215, .255),
        ])
        hood = hood.union(ears_profile).union(scale(ears_profile, xfact=-1, origin=(0, 0)))
    w = width / (hood.bounds[2] - hood.bounds[0])
    h = height / .70

    def placed(shape):
        return translate(scale(shape, w, h, origin=(0, 0)), xoff=x, yoff=z)

    # These courses overlap from back to front. The central field is set
    # behind the outer hood, with a real recessed wall behind the raised roll.
    courses = (
        ("gable_bed", silhouette, -.48, .12, ACCENT),
        ("recess", eye.buffer(.016).intersection(silhouette), .08, .33, SHADE),
        ("hood", hood, -.23, .72, ARCH),
        ("archivolt", rim, .54, 1.0, LIGHT),
    )
    for suffix, outline, low, high, color in courses:
        parts[name + "_" + suffix] = stone_outline(
            placed(outline), wall + low * projection, wall + high * projection, color,
        )
    if ears:
        # Leaf at the summit, with a shallow screen behind it to carry the load.
        tip = Point(0, .723).buffer(.076, quad_segs=9)
        tip = scale(tip, xfact=.67, yfact=.93, origin=(0, .723))
        parts[name + "_finial"] = stone_outline(placed(tip), wall - .20 * projection,
                                                wall + .70 * projection, LIGHT)


def domed_pavilion(parts, name, *, x, z, width, height, wall, projection):
    """A subsidiary square kūṭa with a curved cap over its own gable."""
    depth = projection * 1.92
    center = x, wall - depth * .13
    courses = [(0, .72, .67), (.09, .96, .95), (.16, 1, 1), (.22, .81, .84),
               (.40, .79, .83), (.46, .98, 1.0), (.53, .97, .99), (.59, .90, .94),
               (.67, .80, .84), (.75, .65, .72), (.82, .49, .58),
               (.89, .30, .42), (.94, .21, .33), (1., .12, .20)]
    parts[name + "_pavilion"] = loft_shape(
        SEAT_PLAN, [(z + step * height, width * wx, depth * dy) for step, wx, dy in courses],
        LIGHT, center,
    )
    carved_gable(parts, name, x=x, z=z + height * .16, width=width * .66, height=height * .53,
                 wall=center[1] + .37 * depth, projection=projection * .45)


def curved_roof(parts, kind):
    principal = kind == "principal"
    profile = PRINCIPAL if principal else NANDI
    plan = PRINCIPAL_PLAN if principal else EMERGENT_PLAN
    curve = PRINCIPAL_CURVE if principal else NANDI_CURVE
    roof = profile.roof_start - .002
    span = .904 - roof
    samples = np.unique(np.r_[np.linspace(0, 1, 49), curve.x])
    sizes = curve(samples)
    parts["curved_roof"] = loft_shape(
        plan, [(roof + t * span, *size) for t, size in zip(samples, sizes)], BODY,
    )
    # A low band only at the springing leaves the lateral roof curve continuous.
    skirt = [.035, .049, .065, .090, .11] if principal else [.055, .073, .091, .13, .16]
    parts["springing_eave"] = loft_shape(plan, [
        (roof + t * span, *np.minimum(curve(t) * mult, 1.0))
        for t, mult in zip(skirt, (.965, .995, 1.007, 1.004, .966))
    ], LIGHT)

    tiers = (.24, .47, .69) if principal else (.26, .60)
    for i, t in enumerate(tiers, start=1):
        width, depth = curve(t)
        z = roof + t * span
        decoration = f"roof_{i}"
        if principal:
            center = .495 * depth
            carved_gable(parts, decoration, x=0, z=z, width=width * .244, height=span * .19,
                         wall=center - .061, projection=.142, ears=True)
            for sign, side in [(-1, "left"), (1, "right")]:
                domed_pavilion(parts, f"{decoration}_{side}", x=sign * width * .242,
                               z=z - .019, width=width * .214, height=span * .215,
                               wall=.426 * depth - .041, projection=.113)
        else:
            # A wider gabled miniature crowns the exposed front of each
            # subsidiary, while the rear stays anchored in the original ratha.
            strength = 1 if i == 1 else .83
            domed_pavilion(parts, decoration, x=0, z=z - .025, width=width * .49,
                           height=span * .28, wall=.548 * depth - .072,
                           projection=.132 * strength)

    # Join the curved shell to the existing crest without changing the seat.
    parts["roof_collar"] = loft_shape(
        SEAT_PLAN, [(.892, .38, .405), (.904, .42, .44), (.910, .42, .44)], ACCENT,
    )


def refined_shrine(kind, *, height=STUDY_HEIGHT, width=None, depth=None, bottom_seat=None, top_seat=None):
    """Use the trial's module and bearing dimensions with new curved relief."""
    profile = PRINCIPAL if kind == "principal" else NANDI
    w, d = (.49, .43) if kind == "principal" else (.29, .31)
    width = w * height if width is None else width
    depth = d * height if depth is None else depth
    if not np.isfinite([height, width, depth]).all() or min(height, width, depth) <= 0:
        raise ValueError("height, width and depth must be finite and positive")
    # Reuse the proven lower form and bearing surfaces exactly. Generate the
    # new roof and relief directly between those interfaces.
    template = build_shrine(
        kind, width=1, depth=1,
        bottom_seat=None if bottom_seat is None else np.asarray(bottom_seat) / [width, depth],
        top_seat=None if top_seat is None else np.asarray(top_seat) / [width, depth],
    )
    parts = {name: mesh for name, mesh in template.items()
             if not name.startswith(("roof_1", "roof_2", "roof_3", "shaft_blind"))}

    if kind == "nandi":
        # Give the façade more depth without shifting the ratha or either
        # bearing. Widen only the exposed shoulder and upper plinth below the roof.
        for name in ("plinth_mouldings", "shaft", "capital"):
            mesh = parts[name]
            xyz = mesh.vertices.copy()
            radial = np.clip(xyz[:, 1], 0, None)
            z = xyz[:, 2]
            emergence = np.interp(z, [0, .024, .095, .23, .39, .47], [0, 0, .37, .34, .32, .14])
            xyz[:, 1] += radial * emergence
            xyz[:, 0] *= 1 + .16 * radial * (.8 - z)
            mesh.vertices = xyz
        for sign, side in [(-1, "left"), (1, "right")]:
            parts[f"nandi_{side}_pilaster"] = loft_shape(
                SEAT_PLAN, [(.121, .109, .120), (.145, .083, .091), (.337, .074, .096),
                            (.355, .102, .109), (.387, .111, .117)], LIGHT,
                (sign * .104, .390),
            )

    source_face = profile.shaft_depth * (.64 if kind == "nandi" else .49)
    carved_gable(parts, "shaft_gavaksha", x=0, z=profile.foot + .064,
                 width=.295 if kind == "nandi" else .263, height=.228,
                 wall=source_face - .006, projection=.124, ears=kind == "principal")
    curved_roof(parts, kind)
    for mesh in parts.values():
        mesh.apply_scale([width, depth, height])
    return parts
