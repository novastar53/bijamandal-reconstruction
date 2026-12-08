"""Standalone normalized Bhūmija stone reliefs for the v10.4 review.

Coordinates are x across the face, z up, and y positive out of the stone.
Hardy's figures supply landmarks and relationships. All depths are trials.
"""

from dataclasses import dataclass

import numpy as np
import trimesh
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt
from shapely import affinity, union_all
from shapely.geometry import LineString, box


@dataclass(frozen=True)
class Ribbon:
    name: str
    width: float
    start: tuple[float, float]
    curves: tuple[tuple, ...]

    def outline(self):
        samples = [self.start]
        t = np.linspace(0, 1, 25)[1:, None]
        for p1, p2, p3 in self.curves:
            p0 = np.asarray(samples[-1])
            samples.extend((1 - t)**3 * p0 + 3 * t * (1 - t)**2 * np.asarray(p1)
                           + 3 * t**2 * (1 - t) * np.asarray(p2) + t**3 * np.asarray(p3))
        return LineString(samples).buffer(self.width / 2, quad_segs=8)


def ribbon(name, width, start, *curves):
    return Ribbon(name, width, start, curves)


# Left half of the bilateral motif. The paired scrolls flank a split crown.
LINEAR = (
    ribbon("Outer arch", .34, (-.77, .17),
           ((-1.66, .18), (-2.43, .71), (-2.28, 1.65)),
           ((-2.18, 2.38), (-1.47, 2.81), (-.76, 2.94)),
           ((-.57, 2.99), (-.53, 3.17), (-.49, 3.43))),
    ribbon("Inner rib", .22, (-.35, .29),
           ((-.86, .37), (-1.18, .87), (-1.00, 1.31)),
           ((-.85, 1.68), (-.48, 1.82), (0, 1.92))),
    ribbon("Outer ear", .23, (-1.43, .16),
           ((-2.34, .18), (-2.77, .72), (-2.63, 1.22)),
           ((-2.53, 1.54), (-2.97, 1.64), (-2.89, 1.38))),
    ribbon("Shoulder scroll", .14, (-1.94, 2.30),
           ((-2.21, 2.46), (-1.98, 2.81), (-1.72, 2.75)),
           ((-1.46, 2.70), (-1.54, 2.47), (-1.69, 2.52))),
    ribbon("Finial", .26, (0, 2.01),
           ((0, 2.33), (-.33, 2.56), (-.28, 2.85)),
           ((-.22, 3.14), (-.72, 3.26), (-.88, 3.54)),
           ((-1.06, 3.92), (-.36, 4.00), (-.44, 3.65)),
           ((-.47, 3.52), (-.60, 3.56), (-.62, 3.66))),
    ribbon("Basal termination", .22, (0, 1.30),
           ((-.02, .94), (-.02, .77), (-.28, .64)),
           ((-.70, .61), (-.59, .10), (-.33, .20)),
           ((-.18, .26), (-.22, .45), (-.34, .40))),
)

PIPAL = (
    ribbon("Leaf perimeter", .24, (-.22, .26),
           ((-.85, .43), (-.79, 1.12), (-1.40, 1.93)),
           ((-2.17, 2.86), (-1.72, 3.59), (-.82, 3.71)),
           ((-.39, 3.79), (-.16, 3.95), (0, 4.36))),
    ribbon("Inner leaf rib", .17, (-.12, .29),
           ((-.54, .62), (-.43, 1.20), (-.82, 1.97)),
           ((-1.20, 2.64), (-.41, 2.85), (-.38, 2.40)),
           ((-.36, 2.22), (-.56, 2.19), (-.62, 2.31))),
    ribbon("Inner pendant", .16, (-.13, 2.70),
           ((-.52, 2.89), (-.55, 3.27), (-.31, 3.46))),
    ribbon("Side scroll", .22, (-1.63, .49),
           ((-1.06, .69), (-1.33, 1.25), (-1.73, 1.61)),
           ((-2.04, 1.90), (-1.93, 2.15), (-1.64, 2.15))),
    ribbon("Crest lobes", .18, (0, 3.91),
           ((-.20, 4.06), (-.62, 4.06), (-.64, 4.42)),
           ((-.66, 4.67), (-.27, 4.62), (-.29, 4.37)),
           ((-.29, 4.26), (-.13, 4.34), (0, 4.73))),
    ribbon("Basal bud", .16, (0, .35),
           ((-.33, .48), (-.31, .75), (0, 1.05))),
    ribbon("Basal rail", .20, (-1.92, .21), ((-1.30, .21), (-.72, .21), (0, .21))),
)

BORDER = (
    ribbon("Border scroll", .13, (-.29, .20),
           ((-.02, .31), (-.07, .54), (-.26, .64)),
           ((-.42, .78), (-.25, .92), (-.15, .81))),
    ribbon("Border companion", .11, (.17, .17),
           ((.39, .31), (.10, .45), (.01, .57)),
           ((-.06, .69), (.15, .84), (.30, .74))),
)

FIELD_WIDTH = 12.0
REPEAT = 4.0
STAGGER = 2.0
MOTIF_WIDTH = 6.0
BORDER_WIDTH = 1.0
DEPTHS = {"shallow": .18, "middle": .34, "deep": .56}
BACKING = .52


def mirror(shape):
    return affinity.scale(shape, xfact=-1, origin=(0, 0))


def complete(paths=LINEAR):
    """Editable pieces of the complete linear motif, grouped by role."""
    result = {}
    for path in paths:
        left = path.outline()
        result[path.name] = left.union(mirror(left))
    result["Basal termination"] = result["Basal termination"].union(box(-2.87, .04, 2.87, .20))
    return result


def partial(paths=LINEAR):
    """Left-hand partial with an abbreviated crest and a straight inner seam."""
    clip = box(-3, 0, -.62, 3.03)
    result = {}
    for name, shape in complete(paths).items():
        if name != "Finial":
            clipped = affinity.translate(shape.intersection(clip), xoff=.62)
            result[name] = affinity.scale(clipped, xfact=.81, yfact=.81, origin=(0, 0))
    tip = ribbon("Abbreviated crest", .18, (-.75, 2.10),
                 ((-.94, 2.25), (-1.17, 2.56), (-.89, 2.48)),
                 ((-.74, 2.47), (-.59, 2.33), (-.59, 2.19)))
    result[tip.name] = tip.outline()
    return result


def pipal_leaf(paths=PIPAL):
    left = {curve.name: curve.outline() for curve in paths}
    return {name: shape.union(mirror(shape)) for name, shape in left.items()}


def border_layers(height):
    """A 1-unit scroll strip at x=-.5…+.5 and exterior projecting courses."""
    rails = [box(-.49, 0, -.38, height), box(.39, 0, .49, height)]
    scrolls, risers, caps = [], [], []
    for z in np.arange(0, height, 1):
        for path in BORDER:
            shape = path.outline()
            scrolls.append(affinity.translate(shape if z % 2 == 0 else mirror(shape), yoff=z))
    for z in np.arange(0, height, STAGGER):
        risers.append(box(.41, z + .18, 1.32, min(z + 1.38, height)))
        caps.append(box(.47, z + .52, 1.32, min(z + 1.27, height)))
    return [(union_all(rails), .62), (union_all(scrolls), .78),
            (union_all(risers), .50), (union_all(caps), 1.)]


def placements(repeats=3):
    """Rows are indexed from the bottom. Partial x positions mark the inner seam."""
    for row in range(repeats):
        z = row * REPEAT
        yield "complete", 0., z
        yield "left partial", -4., z
        yield "right partial", 4., z
        if row + 1 < repeats:
            yield "left partial", -2., z + STAGGER
            yield "right partial", 2., z + STAGGER


def jala_layers(repeats=3):
    complete_parts = union_all(list(complete().values()))
    half = union_all(list(partial().values()))
    shapes = {"complete": complete_parts, "left partial": half, "right partial": mirror(half)}
    carving = [affinity.translate(shapes[name], xoff=x, yoff=z) for name, x, z in placements(repeats)]
    bridge = []
    for n in range(2 * repeats - 1):
        z = n * STAGGER
        # Short bands terminate at the partials. Recessed rectangular fields separate them.
        edge = 2.89 if n % 2 == 0 else 4.89
        for k in range(4):
            band = box(edge + .04, z + .15 + k * .26, edge + 1.06, z + .28 + k * .26)
            bridge.extend((band, mirror(band)))
    layers = [(union_all(carving), .91), (union_all(bridge), .54)]
    for shape, level in border_layers(repeats * REPEAT):
        outer = affinity.translate(shape, xoff=FIELD_WIDTH / 2 + BORDER_WIDTH / 2)
        layers.append((outer.union(mirror(outer)), level))
    return layers


def relief_grid(layers, bounds, depth, pitch=.038, *, bevel_width=.096):
    """Use a bevelled height field with a shared stone backing and no internal shells."""
    x0, z0, x1, z1 = bounds
    x = np.linspace(x0, x1, int(np.ceil((x1 - x0) / pitch)) + 1)
    z = np.linspace(z0, z1, int(np.ceil((z1 - z0) / pitch)) + 1)
    dx, dz = x[1] - x[0], z[1] - z[0]
    front = np.zeros((len(z), len(x)))
    # Rasterize the carving footprint on a subpixel lattice before sampling the bevel.
    # Use a padded mask so an edge that reaches the stone boundary keeps its shape.
    subpixels = 4
    margin = max(.14, bevel_width + .044)
    padding = int(np.ceil(max(.12, bevel_width + .024) * subpixels / min(dx, dz)))
    nx = (len(x) - 1) * subpixels + 1 + 2 * padding
    nz = (len(z) - 1) * subpixels + 1 + 2 * padding
    limits = box(x0 - margin, z0 - margin, x1 + margin, z1 + margin)

    def pixels(coords):
        return [(round((px - x0) * subpixels / dx) + padding,
                 round((pz - z0) * subpixels / dz) + padding) for px, pz in coords]

    for shape, level in layers:
        mask = Image.new("1", (nx, nz))
        draw = ImageDraw.Draw(mask)
        for polygon in polygon_members(shape.intersection(limits)):
            draw.polygon(pixels(polygon.exterior.coords), fill=1)
            for hole in polygon.interiors:
                draw.polygon(pixels(hole.coords), fill=0)
        distance = distance_transform_edt(np.asarray(mask, dtype=bool),
                                          sampling=(dz / subpixels, dx / subpixels))
        sampled = distance[padding:-padding:subpixels, padding:-padding:subpixels]
        lip = np.clip((sampled - min(dx, dz) / (2 * subpixels)) / bevel_width, 0, 1)
        bevel = lip**2 * (3 - 2 * lip)
        np.maximum(front, depth * level * bevel, out=front)
    return x, z, front


def polygon_members(geometry):
    """Yield the polygon members of a clipped Shapely geometry."""
    if geometry.is_empty:
        return
    if geometry.geom_type == "Polygon":
        yield geometry
    elif hasattr(geometry, "geoms"):
        for part in geometry.geoms:
            yield from polygon_members(part)


def stone_mesh(x, z, front):
    xx, zz = np.meshgrid(x, z)
    surface = np.column_stack((xx.ravel(), front.ravel(), zz.ravel()))
    ids = np.arange(front.size).reshape(front.shape)
    a, b = ids[:-1, :-1].ravel(), ids[:-1, 1:].ravel()
    c, d = ids[1:, :-1].ravel(), ids[1:, 1:].ravel()
    top = np.concatenate((np.column_stack((a, d, b)), np.column_stack((a, c, d))))
    ring = np.concatenate((ids[0, :-1], ids[:-1, -1], ids[-1, :0:-1], ids[:0:-1, 0]))
    lower = surface[ring].copy()
    lower[:, 1] = -BACKING
    i = np.arange(len(ring)) + len(surface)
    j, following = np.roll(i, -1), np.roll(ring, -1)
    walls = np.concatenate((np.column_stack((ring, following, j)), np.column_stack((ring, j, i))))
    back_id = len(surface) + len(lower)
    back = np.column_stack((i, j, np.full(len(i), back_id)))
    vertices = np.vstack((surface, lower, [np.mean(x), -BACKING, np.mean(z)]))
    mesh = trimesh.Trimesh(vertices, np.vstack((top, walls, back)), process=False)
    mesh.visual.face_colors = [190, 160, 122, 255]
    return mesh


def built_study():
    """Yield meshes and sampled sections for each standalone review asset."""
    layouts = {
        "linear-complete": ([(s, .9) for s in complete().values()], (-3.16, -.12, 3.16, 4.12)),
        "linear-partial": ([(s, .9) for s in partial().values()], (-2.14, -.12, 0, 2.78)),
        "pipal-leaf": ([(s, .93) for s in pipal_leaf().values()], (-2.24, 0, 2.24, 4.96)),
        "cardinal-border": (border_layers(4), (-.59, 0, 1.32, 4)),
    }
    for name, (layers, bounds) in layouts.items():
        grid = relief_grid(layers, bounds, DEPTHS["middle"], pitch=.026)
        yield name, stone_mesh(*grid), grid
    for name, depth in DEPTHS.items():
        grid = relief_grid(jala_layers(), (-7.82, 0, 7.82, 3 * REPEAT), depth)
        yield f"jala-{name}", stone_mesh(*grid), grid
