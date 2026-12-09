"""Monumental mahānāsī component study. The accepted bore and placement are shared with v10.5."""

import numpy as np
import trimesh as tm
from shapely import affinity, constrained_delaunay_triangles, union_all
from shapely.geometry import LineString, Polygon, box
from shapely.geometry.polygon import orient

from bijamandal_v9_4_first_bhumi import caploft
from gavaksha_v10_4b import closed, paired, variable_band
from mahanasi_v10_5 import (APERTURE_CENTRE, BORE_DEPTHS, COURSE, CUP_LIP, ELEVATION_FRAME,
                           RECESS, RIM, STONE, cup, disk, outline as accepted_outline, stone)

DEEP_RECESS = BORE_DEPTHS["deep"]
APERTURE_RX, APERTURE_RZ = .226, .227
# A fillet, large roll, hollow, inner bead, foliate landing, and outer roll.
# Each pair is an offset from the aperture and outward depth, in normalized units.
ARCHIVOLT_PROFILE = (
    (.001, .101), (.006, .119), (.010, .143), (.016, .152), (.022, .145),
    (.027, .127), (.030, .118), (.035, .137), (.039, .137), (.042, .111),
    (.052, .106), (.077, .106), (.085, .110), (.088, .124), (.093, .141),
    (.099, .151), (.107, .147), (.114, .129), (.118, .104), (.118, .073), (.001, .073),
)


def onion_frame():
    """A narrower upper neck and recurving shoulders within the original seat."""
    return closed((0, .154), ((-.24, .148), (-.350, .183), (-.393, .358)),
                  ((-.455, .584), (-.317, .694), (-.192, .738)),
                  ((-.091, .778), (-.049, .798), (-.026, .830)),
                  ((-.017, .845), (-.008, .877), (0, .893)),
                  ((.008, .877), (.017, .845), (.026, .830)),
                  ((.049, .798), (.091, .778), (.192, .738)),
                  ((.317, .694), (.455, .584), (.393, .358)),
                  ((.350, .183), (.24, .148), (0, .154)))


def _arch_point(offset, angle, centre=APERTURE_CENTRE, rx=APERTURE_RX, rz=APERTURE_RZ):
    return np.array([centre[0] + (rx + offset)*np.sin(angle), centre[1] + (rz + offset)*np.cos(angle)])


def archivolt(*, centre=APERTURE_CENTRE, rx=APERTURE_RX, rz=APERTURE_RZ, offset_scale=1.):
    """Sweep a closed compound moulding and triangulate its two open-foot returns."""
    profile = np.asarray(ARCHIVOLT_PROFILE)
    profile[:, 0] *= offset_scale
    count = 169
    # Terminate the moulding just above the sill, leaving the accepted throat open.
    finish = np.minimum(2.70, np.arccos(np.clip((.172 - centre[1])/(rz + profile[:, 0]), -1, 1)))
    angle = np.linspace(-1, 1, count)[:, None] * finish
    x, z = _arch_point(profile[:, 0], angle, centre, rx, rz)
    vertices = np.stack((x, np.broadcast_to(profile[:, 1], x.shape), z), axis=2).reshape(-1, 3)
    rings = np.arange(len(vertices)).reshape(count, -1)
    a, b = rings[:-1], np.roll(rings[:-1], -1, axis=1)
    c, d = rings[1:], np.roll(rings[1:], -1, axis=1)
    walls = np.vstack((np.stack((a, b, d), axis=-1).reshape(-1, 3),
                       np.stack((a, d, c), axis=-1).reshape(-1, 3)))
    lookup = {tuple(point): i for i, point in enumerate(profile)}
    caps = np.asarray([[lookup[point] for point in triangle.exterior.coords[:3]]
                       for triangle in constrained_delaunay_triangles(Polygon(profile)).geoms])
    mesh = tm.Trimesh(vertices, np.vstack((walls, caps[:, ::-1], caps + rings[-1, 0])), process=False)
    mesh.fix_normals()
    mesh.visual.face_colors = [*RIM, 255]
    return mesh


def vine_scroll():
    """One continuous stem with returning, attached curl branches."""
    points = _arch_point(.062 + .008*np.cos(np.linspace(-2.54, 2.54, 191)*6), np.linspace(-2.54, 2.54, 191)).T
    stems = [LineString(points).buffer(.0054)]
    for angle in np.linspace(-2.45, 2.45, 15):
        start = _arch_point(.062 + .008*np.cos(angle*6), angle)
        radial = np.array([np.sin(angle), np.cos(angle)])
        tangent = np.array([np.cos(angle), -np.sin(angle)])
        centre = start - .010*radial + .010*tangent
        t = np.linspace(0, 1.62*np.pi, 45)
        curl = centre + (.018 - .013*t/t[-1])[:, None]*(np.cos(t)[:, None]*radial + np.sin(t)[:, None]*tangent)
        stems.append(LineString(np.vstack((start, curl))).buffer(.0052))
        tip = start + .013*radial - .013*tangent
        stems.append(Polygon([start-.004*tangent, start+.005*tangent, tip+.004*radial, tip]))
    return union_all(stems)


def lateral_ornament():
    """Branches rise and fold back from the foot of the onion into the masonry."""
    trunk = variable_band((.065, .070, .056, .024), (-.245, .191),
                          ((-.343, .169), (-.454, .182), (-.447, .268)),
                          ((-.446, .331), (-.413, .396), (-.477, .456)),
                          ((-.490, .476), (-.480, .515), (-.449, .499)))
    fork = variable_band((.042, .058, .018), (-.395, .257),
                         ((-.421, .302), (-.490, .322), (-.464, .374)),
                         ((-.432, .414), (-.400, .391), (-.418, .373)))
    foot = variable_band((.032, .051, .014), (-.404, .233),
                         ((-.465, .211), (-.486, .247), (-.470, .287)),
                         ((-.452, .307), (-.450, .284), (-.460, .278)))
    stem = variable_band((.011, .018, .013, .006), (-.265, .194),
                         ((-.351, .175), (-.444, .202), (-.437, .274)),
                         ((-.435, .342), (-.415, .392), (-.468, .460)),
                         ((-.477, .479), (-.470, .493), (-.456, .490)))
    leaf = variable_band((.013, .023, .006), (-.426, .295),
                         ((-.444, .327), (-.472, .337), (-.459, .365)),
                         ((-.452, .379), (-.430, .395), (-.418, .380)))
    ground = affinity.scale(paired(union_all((trunk, fork, foot))), .976, 1, origin=(0, 0))
    detail = affinity.scale(paired(union_all((stem, leaf))), .976, 1, origin=(0, 0)).intersection(ground)
    return {"flowing lateral stone": stone(ground, -.075, .102),
            "returning lateral veins": stone(detail, .092, .133, RIM)}


def _face_depth(x, z):
    """Relief field for the joined brows, eyes, muzzle, nostrils and biting jaw."""
    def form(cx, cz, wx, wz, height):
        return height*np.exp(-((x-cx)/wx)**2 - ((z-cz)/wz)**2)

    xx = np.abs(x)
    hood = .008*np.exp(-((x/.101)**2 + ((z-.915)/.055)**2))
    brow = .032*np.exp(-((xx-.040)/.036)**2 - ((z-(.923+.12*(.05-xx)))/.010)**2)
    orbit = -.012*np.exp(-((xx-.045)/.024)**2 - ((z-.907)/.012)**2)
    eye = .056*np.exp(-((xx-.045)/.019)**2 - ((z-.907)/.012)**2)
    gaze = -.016*np.exp(-((xx-.047)/.006)**2 - ((z-.905)/.005)**2)
    bridge = form(0, .902, .017, .037, .036) + form(0, .882, .025, .012, .030)
    cheek = .032*np.exp(-((xx-.064)/.023)**2 - ((z-.881)/.015)**2)
    nostril = -.016*np.exp(-((xx-.020)/.009)**2 - ((z-.879)/.006)**2)
    lip = form(0, .869, .053, .008, .023) + form(0, .846, .051, .009, .025)
    mouth = form(0, .858, .055, .009, -.029)
    teeth = .035*np.exp(-((xx-.029)/.008)**2 - ((z-.855)/.011)**2)
    crest = .044*np.exp(-((xx-.068)/.019)**2 - ((z-(.958-.27*np.abs(xx-.068)))/.015)**2)
    crown_hollow = -.016*np.exp(-((xx-.067)/.008)**2 - ((z-.951)/.007)**2)
    return np.clip(.083 + hood + brow + orbit + eye + gaze + bridge + cheek + nostril + lip + mouth
                   + teeth + crest + crown_hollow, .063, .165)


def monster_finial():
    """An individually reviewable stone face with an attached curving mane."""
    face = closed((0, .810), ((-.051, .810), (-.096, .849), (-.101, .882)),
                  ((-.122, .907), (-.108, .945), (-.099, .962)),
                  ((-.092, .994), (-.058, .991), (-.025, .956)),
                  ((-.017, .967), (-.010, .979), (0, .982)),
                  ((.010, .979), (.017, .967), (.025, .956)),
                  ((.058, .991), (.092, .994), (.099, .962)),
                  ((.108, .945), (.122, .907), (.101, .882)),
                  ((.096, .849), (.051, .810), (0, .810)))
    edge = np.asarray(orient(face).exterior.coords)[:-1]
    centre = np.array([0., .896])
    fractions = np.linspace(1., .015, 62)
    rings = [edge, *(centre + scale*(edge-centre) for scale in fractions)]
    mesh = caploft(rings, [-.052, *(.077+i*.00001 for i in range(len(fractions)))], STONE)
    n = len(edge)
    front = np.r_[np.arange(n, n*len(rings)), len(mesh.vertices)-1]
    coords = mesh.vertices[front, :2]
    edge_weight = np.r_[np.repeat(np.clip((1-fractions)*7, 0, 1), n), 1.]
    mesh.vertices[front, 2] = .075 + edge_weight*(_face_depth(*coords.T)-.075)
    mesh.apply_transform(ELEVATION_FRAME)
    mesh.fix_normals()
    mane = variable_band((.035, .034, .019, .009), (-.059, .847),
                         ((-.120, .817), (-.166, .851), (-.150, .885)),
                         ((-.145, .896), (-.135, .916), (-.112, .903)),
                         ((-.100, .896), (-.117, .869), (-.128, .883)))
    fluting = variable_band((.009, .009, .007), (-.072, .845),
                            ((-.112, .830), (-.153, .852), (-.144, .884)),
                            ((-.140, .899), (-.124, .907), (-.113, .900)))
    mane = mane.buffer(.00025).buffer(-.00025).simplify(.00012)
    inlay = fluting.intersection(mane).simplify(.00012)
    return {"sculpted monster face": mesh, "finial mane": stone(paired(mane), -.016, .102),
            "finial mane fluting": stone(paired(inlay), .091, .119, RIM)}


def supports():
    """Moulded lower courses and a barrel with rear bedding clear of the cup."""
    profiles = [
        (0, .479, .112), (.017, .485, .133), (.034, .479, .137), (.043, .458, .114),
        (.064, .447, .098), (.081, .453, .115), (.098, .469, .142), (.109, .485, .156),
        (.127, .479, .160), (.141, .468, .131),
    ]
    stone_rings = [np.array([[-w, -.194], [w, -.194], [w, y], [-w, y]]) for z,w,y in profiles]
    plinth = caploft(stone_rings, [z for z, _, _ in profiles], COURSE)
    feet = paired(box(.141, .123, .471, .194))
    foot_roll = paired(box(.129, .148, .477, .168))
    shell_rings = []
    roof = np.linspace(0, np.pi, 93)
    for width, rise in ((.386, .413), (.405, .446), (.408, .457), (.399, .450)):
        shell_rings.append(np.vstack(([-width, .121], [width, .121], np.c_[width*np.cos(roof), .347+rise*np.sin(roof)])))
    body = caploft(shell_rings, [-.296, -.234, -.118, -.071], COURSE)
    body.apply_transform(ELEVATION_FRAME)
    body.fix_normals()
    parts = {"profiled sill and plinth": plinth,
             "paired supporting flights": stone(feet, -.163, .126, COURSE),
             "supporting roll": stone(foot_roll, .063, .157, RIM),
             "embedded barrel": body}
    for no, (span, low, high, end) in enumerate(((.432, .298, .323, .046), (.448, .318, .339, .066), (.418, .331, .357, .043))):
        parts[f"longitudinal springing {no+1}"] = stone(paired(box(.362, low, span, high)), -.283, end, RIM if no==1 else STONE)
    parts["bowl bedding"] = stone(disk(*APERTURE_CENTRE, .241, .242), -.117, -.053, RECESS)
    # A tapering neck carries the crest and broadens into the lower latā collar.
    necks = [(.785, .071, .006), (.859, .083, .033), (.912, .097, .013),
             (.944, .112, -.057), (.973, .130, -.065), (1., .138, -.070)]
    footing = [np.array([[-w, -.208], [w, -.208], [w, y], [-w, y]]) for z,w,y in necks]
    parts["crest-to-lata neck"] = caploft(footing, [z for z, _, _ in necks], COURSE)
    collar = closed((0., .948), ((-.060, .947), (-.085, .946), (-.133, .957)),
                    ((-.148, .966), (-.109, .973), (0, .970)),
                    ((.109, .973), (.148, .966), (.133, .957)),
                    ((.085, .946), (.060, .947), (0., .948)))
    parts["lata collar"] = stone(collar, -.181, -.054, RIM)
    return parts


def components():
    _, aperture = accepted_outline()
    outline = onion_frame()
    core = outline.difference(aperture)
    bowl = disk(*APERTURE_CENTRE, APERTURE_RX, APERTURE_RZ)
    outer_edge = outline.difference(outline.buffer(-.013)).difference(aperture)
    # Join the two moulure returns to the opening at its foot without spanning it.
    edge = stone(outer_edge, .087, .117, RIM)
    filigree = vine_scroll()
    throat = stone(box(-.086, .147, .086, .266), CUP_LIP-DEEP_RECESS-.039,
                   CUP_LIP - .82*DEEP_RECESS, RECESS)
    return {**supports(), "onion gable": stone(core, -.073, .102), "outer onion roll": edge,
            "concentric archivolts": archivolt(), "annulus vine": stone(filigree, .101, .147, RIM),
            "recessed bowl": cup(bowl, DEEP_RECESS), "inset throat": throat,
            **lateral_ornament(), **monster_finial()}
