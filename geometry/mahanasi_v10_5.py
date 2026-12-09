"""Normalized mahānāsī and embedded cardinal śālā study, with +Y outward."""

import numpy as np
import trimesh as tm
from shapely import affinity, union_all
from shapely.geometry import Point, box
from shapely.geometry.polygon import orient

from bijamandal_v10_0_access import extrude
from bijamandal_v9_4_first_bhumi import caploft
from gavaksha_v10_4b import closed, paired, variable_band
from mahanasi_v1 import scroll

STONE = (184, 149, 113)
RIM = (202, 167, 130)
RECESS = (142, 111, 85)
COURSE = (170, 133, 103)
APERTURE_CENTRE = (0., .452)
CUP_LIP = .102
BORE_DEPTHS = {"shallow": .072, "deep": .132}
# Extrude +Z into +Y without reflecting the elevations used in the drawings.
ELEVATION_FRAME = np.eye(4)[[0, 2, 1, 3]]


def disk(x, z, width, height):
    return affinity.scale(Point(x, z).buffer(1, quad_segs=24), width, height, origin=(x, z))


def outline():
    """A pointed envelope over a near-round aperture that opens between the feet."""
    outer = closed((0, .157), ((-.16, .15), (-.34, .168), (-.377, .375)),
                   ((-.425, .553), (-.348, .654), (-.197, .713)),
                   ((-.077, .761), (-.047, .776), (0, .846)),
                   ((.047, .776), (.077, .761), (.197, .713)),
                   ((.348, .654), (.425, .553), (.377, .375)),
                   ((.34, .168), (.16, .15), (0, .157)))
    entrance = disk(*APERTURE_CENTRE, .226, .227).union(box(-.086, .147, .086, .285))
    return outer, entrance


def stone(shape, back, front, color=STONE):
    meshes = extrude(shape, back, front, color)
    mesh = tm.util.concatenate(meshes)
    mesh.apply_transform(ELEVATION_FRAME)
    return mesh


def surround(shape, offset, width):
    return shape.buffer(offset + width).difference(shape.buffer(offset))


def cup(shape, depth, *, centre=APERTURE_CENTRE):
    """A closed cup with a real returning bowl and a flat rear bed."""
    edge = np.asarray(orient(shape, 1.0).exterior.coords)[:-1]
    centre = np.asarray(centre)
    # Caploft works in the x/z drawing plane before the depth axis is exchanged.
    factors = np.linspace(1., .012, 28)
    rings = [edge, *(centre + f * (edge - centre) for f in factors)]
    levels = [CUP_LIP - depth - .039, *(CUP_LIP - depth * np.sqrt(1 - f**2) for f in factors)]
    mesh = caploft(rings, levels, RECESS)
    mesh.apply_transform(ELEVATION_FRAME)
    mesh.fix_normals()
    return mesh


def crest():
    mask = disk(0, .867, .087, .059).union(disk(0, .822, .057, .041))
    mane = variable_band((.034, .051, .020), (-.061, .850),
                         ((-.125, .855), (-.120, .930), (-.076, .925)),
                         ((-.041, .921), (-.041, .870), (-.050, .881)))
    brow = variable_band((.015, .028, .015), (-.011, .874),
                         ((-.029, .914), (-.064, .910), (-.078, .879)),
                         ((-.088, .865), (-.074, .861), (-.058, .874)))
    whisker = variable_band((.034, .043, .018), (-.026, .825),
                            ((-.11, .775), (-.156, .837), (-.124, .862)),
                            ((-.108, .887), (-.094, .856), (-.114, .847)))
    hollow = paired(disk(-.040, .866, .018, .013)).union(disk(0, .809, .034, .010))
    fields = mask.union(paired(mane.union(whisker))).difference(hollow)
    eyes = paired(disk(-.041, .866, .011, .009))
    return {"crest_ground": stone(mask.union(paired(whisker)), .003, .088),
            "crest_lobes_and_scrolls": stone(fields, .069, .142),
            "crest_brows_eyes_and_nose": stone(paired(brow).union(eyes).union(disk(0, .849, .020, .018)), .091, .154, RIM)}


def monumental_gavaksha(depth):
    outer, aperture = outline()
    field = outer.difference(aperture)
    bowl = disk(*APERTURE_CENTRE, .226, .227)
    parts = {"onion_frame": stone(field, -.061, .095), "recessed_cup": cup(bowl, depth),
             "inset_aperture_throat": stone(box(-.086, .147, .086, .266), CUP_LIP-depth-.039,
                                            CUP_LIP - .82*depth, RECESS)}
    for i, (offset, width, front) in enumerate(((.000, .012, .137), (.016, .007, .147), (.080, .011, .126))):
        parts[f"concentric_moulding_{i}"] = stone(surround(aperture, offset, width).intersection(field), .084, front, RIM)
    skin = field.difference(outer.buffer(-.018))
    parts["onion_edge_roll"] = stone(skin, .078, .125, RIM)
    west = closed((-.27, .202), ((-.34, .172), (-.494, .169), (-.472, .245)),
                  ((-.446, .317), (-.477, .349), (-.482, .401)),
                  ((-.521, .488), (-.478, .548), (-.435, .506)),
                  ((-.377, .460), (-.391, .379), (-.365, .341)),
                  ((-.343, .288), (-.315, .237), (-.27, .202)))
    vein = variable_band((.012, .028, .008), (-.328, .211),
                         ((-.487, .247), (-.366, .398), (-.452, .483)),
                         ((-.48, .507), (-.477, .459), (-.454, .443)))
    ears = paired(west)
    ear_carving = paired(vein.union(union_all([scroll(-.417, z, .027, 1.3) for z in (.25, .314, .381, .45)])))
    parts["lateral_ears"] = stone(ears, -.053, .084)
    parts["lateral_scrollwork"] = stone(ear_carving.intersection(ears), .077, .128, RIM)
    angles = np.linspace(-2.46, 2.46, 17)
    curls = [scroll(.285*np.sin(a), .452+.283*np.cos(a), .023, a + .35) for a in angles]
    band = surround(aperture, .029, .050).intersection(field)
    parts["foliate_band"] = stone(union_all(curls).intersection(band), .088, .129, RIM)
    beads = [disk(.232*np.sin(a), .452+.233*np.cos(a), .005, .007) for a in np.linspace(-2.53, 2.53, 35)]
    parts["beaded_aperture"] = stone(union_all(beads).intersection(field), .123, .150, RIM)
    return {**parts, **crest()}


def shrine_supports():
    """A low moulded plinth and a barrel roof whose ridge enters the tower."""
    parts = {}
    for i, (lo, hi, w, d) in enumerate(((0, .033, .48, .101), (.033, .061, .47, .127),
                                        (.061, .094, .454, .099), (.094, .128, .485, .143),
                                        (.128, .152, .486, .165), (.152, .176, .461, .132))):
        profile = box(-w, lo, w, hi)
        parts[f"sill_course_{i}"] = stone(profile, -.197, d, COURSE if i % 2 else STONE)
    pedestals = paired(box(.313, .038, .448, .187))
    parts["paired_supports"] = stone(pedestals, -.162, .149)
    line = np.linspace(0, np.pi, 49)
    base = np.vstack(([-.411, .151], [.411, .151], np.c_[.411*np.cos(line), .356+.463*np.sin(line)]))
    roof = caploft([base*.89 + [0., .033], base*.995, base], [-.303, -.183, -.047], COURSE)
    roof.apply_transform(ELEVATION_FRAME)
    roof.fix_normals()
    parts["rear_barrel_body"] = roof
    for side in (-1, 1):
        side_profile = box(.349, .315, .410, .361)
        parts[f"barrel_springing_{side}"] = stone(affinity.scale(side_profile, side, 1., origin=(0, 0)), -.315, .010, RIM)
    parts["crest_bearing"] = stone(box(-.079, .798, .079, .916), -.193, .051, COURSE)
    parts["return_to_lata"] = stone(box(-.139, .890, .139, 1.), -.212, -.052, COURSE)
    parts["ridge_collar"] = stone(box(-.153, .927, .153, .952), -.182, -.025, RIM)
    return parts
