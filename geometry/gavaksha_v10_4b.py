"""Flat Bhūmija relief study. Stone and recess boundaries share one drawing plane.

All distances are normalized. The profiles are model designs informed by Hardy's
published figures. They are independent of the photograph and mask comparison.
"""

from dataclasses import dataclass

import numpy as np
from shapely import affinity, union_all
from shapely.geometry import Point, Polygon, box
from shapely.geometry.base import BaseGeometry

from gavaksha_v1 import bez
from gavaksha_v10_4 import DEPTHS, FIELD_WIDTH, REPEAT, STAGGER, border_layers, mirror, placements

DEPTH = DEPTHS["middle"]
PANEL_HEIGHT = 3 * REPEAT
PANEL_BOUNDS = (-FIELD_WIDTH / 2 - 1.82, 0., FIELD_WIDTH / 2 + 1.82, PANEL_HEIGHT)
BEVEL = .090
PITCH = .038


def curves(start, segments):
    starts = [start, *(segment[-1] for segment in segments[:-1])]
    return [bez((point, *segment), n=33) for point, segment in zip(starts, segments, strict=True)]


def closed(start, *segments):
    return Polygon(np.vstack([start, *[sample[1:] for sample in curves(start, segments)]])).buffer(0)


def paired(shape):
    return shape.union(mirror(shape))


def variable_band(widths, start, *segments):
    """Sweep variable widths across cubic Bézier centre lines in the drawing plane."""
    outlines = []
    for points, a, b in zip(curves(start, segments), widths[:-1], widths[1:], strict=True):
        direction = np.gradient(points, axis=0)
        normals = direction[:, ::-1] * [-1, 1] / np.linalg.norm(direction, axis=1)[:, None]
        offset = normals * np.linspace(a, b, len(points))[:, None] / 2
        outlines.append(Polygon(np.vstack((points + offset, (points - offset)[::-1]))).buffer(0))
        outlines.extend((Point(points[0]).buffer(a / 2), Point(points[-1]).buffer(b / 2)))
    return union_all(outlines)


@dataclass(frozen=True)
class Carving:
    land: BaseGeometry
    cuts: BaseGeometry
    modelling: tuple[tuple[BaseGeometry, float], ...]

    @property
    def stone(self):
        return self.land.difference(self.cuts)

    def layers(self):
        return ((self.stone, .82), *((shape.intersection(self.stone), level) for shape, level in self.modelling))


def curl(x, z, sx=1., sz=1.):
    """A comma-shaped incision that thickens toward its round head."""
    form = closed((0, 0), ((.32, .13), (.40, .53), (.19, .63)),
                  ((-.02, .73), (-.16, .53), (-.03, .44)),
                  ((.11, .33), (.10, .16), (0, 0)))
    return affinity.translate(affinity.scale(form, xfact=sx, yfact=sz, origin=(0, 0)), x, z)


def complete():
    arch_mass = closed((0, .025), ((-1.27, .02), (-2.37, -.02), (-2.39, 1.45)),
                       ((-2.38, 2.37), (-1.75, 2.64), (-1.02, 2.83)),
                       ((-.59, 2.94), (-.54, 3.27), (0, 3.37)),
                       ((.46, 2.03), (.26, .09), (0, .025)))
    crest = closed((0, 3.93), ((-.28, 4.04), (-.86, 4.04), (-.97, 3.77)),
                   ((-.93, 3.45), (-.68, 3.09), (-1.04, 2.89)),
                   ((-.47, 2.85), (-.03, 2.63), (0, 2.55)),
                   ((.24, 3.06), (.16, 3.65), (0, 3.93)))
    ear = variable_band((.34, .45, .27, .09), (-1.71, .18),
                        ((-2.32, .16), (-2.84, .72), (-2.71, 1.35)),
                        ((-2.64, 1.64), (-2.97, 1.76), (-2.82, 1.97)),
                        ((-2.67, 2.10), (-2.38, 2.02), (-2.53, 1.84)))
    toe = variable_band((.27, .38, .17), (-2.65, .24), ((-2.43, .28), (-2.84, .43), (-2.82, .62)),
                        ((-2.77, .76), (-2.91, .94), (-2.92, .81)))
    shoulder = variable_band((.18, .38, .14), (-1.97, 2.23),
                             ((-2.34, 2.73), (-1.97, 2.96), (-1.67, 2.76)),
                             ((-1.43, 2.62), (-1.69, 2.43), (-1.85, 2.58)))
    base = box(-2.92, .025, 2.92, .22)

    outer_window = closed((-.24, 2.87), ((-.52, 2.57), (-.65, 2.56), (-1.03, 2.49)),
                          ((-1.36, 2.48), (-1.22, 2.34), (-1.49, 2.34)),
                          ((-2.09, 2.28), (-2.23, 1.49), (-1.81, .82)),
                          ((-1.51, .30), (-.92, .17), (-.42, .18)),
                          ((-.92, .47), (-1.20, .94), (-1.15, 1.38)),
                          ((-1.10, 1.81), (-.76, 2.00), (-.15, 2.04)),
                          ((-.32, 2.23), (-.50, 2.63), (-.27, 2.54)),
                          ((-.22, 2.58), (-.26, 2.77), (-.24, 2.87)))
    inner_window = closed((-.12, 1.82), ((-.57, 1.86), (-.96, 1.58), (-.96, 1.17)),
                          ((-.98, .84), (-.85, .57), (-.60, .36)),
                          ((-.51, .32), (-.57, .54), (-.49, .61)),
                          ((-.41, .76), (-.17, .67), (-.23, .53)),
                          ((-.30, .44), (-.38, .57), (-.34, .42)),
                          ((-.24, .31), (-.04, .35), (-.09, .53)),
                          ((-.10, .75), (-.25, .75), (-.19, .85)),
                          ((-.11, 1.01), (-.07, 1.33), (-.09, 1.50)),
                          ((-.15, 1.54), (-.33, 1.59), (-.12, 1.82)))
    shoulder_cut = curl(-1.88, 2.57, .43, .34)
    # The upper pair is incised into the connected crest, with intact stone at its rim.
    crest_cuts = union_all((curl(-.61, 3.23, .95, .82), curl(-.42, 3.72, -.68, .29)))
    crest_cuts = crest_cuts.intersection(paired(crest).buffer(-.065))
    toe_cut = closed((-2.82, .24), ((-2.67, .36), (-2.65, .48), (-2.56, .53)),
                    ((-2.49, .41), (-2.33, .28), (-2.17, .24)),
                    ((-2.35, .20), (-2.64, .23), (-2.82, .24)))
    cheek = closed((-2.91, .26), ((-2.44, .36), (-2.47, 1.71), (-2.50, 1.94)),
                   ((-2.41, 2.14), (-2.01, 2.25), (-1.87, 2.19)),
                   ((-2.20, 1.48), (-2.05, .82), (-1.51, .14)),
                   ((-1.97, .09), (-2.66, .14), (-2.91, .26)))
    cheek_cut = closed((-2.48, 1.14), ((-2.67, .82), (-2.52, .45), (-2.03, .25)),
                       ((-2.27, .54), (-2.36, .78), (-2.30, 1.23)),
                       ((-2.32, 1.43), (-2.45, 1.33), (-2.48, 1.14)))
    # The neck and basal curls read as broad, rounded stone inside the paired openings.
    outer_window = affinity.scale(outer_window, .91, .98, origin=(-1.26, 1.42))
    inner_window = affinity.scale(inner_window, .92, .96, origin=(-.59, 1.05))
    land = paired(union_all((arch_mass, crest, ear, toe, shoulder, cheek))).union(base)
    cuts = paired(union_all((outer_window, inner_window, shoulder_cut, crest_cuts, toe_cut, cheek_cut)))
    inner_crest = variable_band((.15, .24, .30), (-.41, .23),
                                ((-.94, .45), (-1.10, .91), (-1.06, 1.30)),
                                ((-1.02, 1.75), (-.63, 1.94), (0, 1.94)))
    outer_crest = variable_band((.33, .39, .28), (-1.74, .26),
                                ((-2.21, .50), (-2.59, 1.21), (-2.18, 2.15)),
                                ((-1.93, 2.58), (-1.40, 2.57), (-.94, 2.85)))
    return Carving(land, cuts, ((paired(outer_crest.union(inner_crest)), 1.),))


def partial(*, inboard):
    """Handed half-motif drawn with a socket pier and a shoulder merging into the next row."""
    shoulder = -1.10 if inboard else -.98
    land = closed((.12, .08), ((-1.18, .0), (-2.05, .13), (-2.13, 1.24)),
                  ((-2.20, 1.83), (-1.55, 2.00), (-1.48, 2.36)),
                  ((-1.76, 2.58), (shoulder, 2.75), (shoulder, 2.43)),
                  ((-.78, 2.29), (-.34, 2.24), (.15, 2.25)),
                  ((.16, 1.55), (.15, .52), (.12, .08)))
    ear = variable_band((.28, .32, .12), (-1.15, .16), ((-1.74, .28), (-2.06, .93), (-1.93, 1.40)),
                        ((-1.77, 1.68), (-2.11, 1.82), (-1.85, 1.94)))
    pier = box(-.11, .04, .16, 2.09)
    # The windows end beside the pier. The partial remains continuous across the joint.
    outer = closed((-.19, 2.02), ((-.57, 2.06), (-.98, 2.13), (-1.13, 2.32)),
                   ((-1.30, 2.15), (-1.42, 1.99), (-1.59, 1.80)),
                   ((-2.04, 1.27), (-1.73, .44), (-.44, .22)),
                   ((-.83, .56), (-1.02, .92), (-.87, 1.37)),
                   ((-.74, 1.67), (-.54, 1.89), (-.19, 2.02)))
    inner = closed((-.12, 1.70), ((-.70, 1.50), (-.80, .97), (-.54, .62)),
                   ((-.43, .43), (-.24, .33), (-.17, .42)),
                   ((-.33, .67), (-.22, .79), (-.12, .80)),
                   ((-.12, 1.09), (-.12, 1.43), (-.12, 1.70)))
    notch = curl(-1.80, .38, -.45, 1.36)
    return Carving(land.union(ear).union(pier), union_all((outer, inner, notch)), ((ear, .98),))


def courses_and_fields(phases=range(5)):
    """Stepped sockets link the arches. Each holds a lower rectangular field and courses."""
    frames, sockets, treads = [], [], []
    for phase in phases:
        z = phase * STAGGER
        for x in ((-4.,) if phase % 2 == 0 else (-6., -2.)):
            frames.append(box(x - .12, z + .08, x + 1.16, z + 2.06))
            sockets.append(box(x + .14, z + .21, x + .87, z + 1.84))
            treads.extend(box(x + .08, z + start, x + 1.05, z + start + .17)
                          for start in (.82, 1.11, 1.40, 1.69))
    return tuple(paired(union_all(shapes)) for shapes in (frames, sockets, treads))


def compose(layout, course_phases, crest_joints, shoulder_stations):
    """Join the authored ornaments and course bays over a supplied phase schedule."""
    whole, outer, inset = complete(), partial(inboard=False), partial(inboard=True)
    motifs = []
    for kind, x, z in layout:
        design = whole if kind == "complete" else outer if abs(x) == 4 else inset
        reflect = kind == "right partial"

        def place(shape):
            return affinity.translate(mirror(shape) if reflect else shape, x, z)

        motifs.append((kind, x, z, place(design.land), place(design.cuts)))
    land = union_all([motif[3] for motif in motifs])
    windows = union_all([motif[4] for motif in motifs])
    frames, sockets, treads = courses_and_fields(course_phases)
    necks = union_all([box(-.66, z - .19, .66, z + .19) for z in crest_joints])
    joinery = frames.difference(sockets).union(necks)
    # Broad outer webs link the rib to the course pier around the short curled slots.
    saddle = closed((-3.31, 1.96), ((-3.24, 2.30), (-3.02, 2.39), (-2.66, 2.28)),
                    ((-2.41, 2.25), (-2.30, 2.43), (-2.14, 2.37)),
                    ((-2.38, 2.01), (-2.75, 1.36), (-2.99, 1.31)),
                    ((-3.17, 1.37), (-3.36, 1.64), (-3.31, 1.96)))
    saddles = union_all([paired(affinity.translate(saddle, 0, z)) for z in shoulder_stations])
    slots = union_all([paired(curl(-3.02, z + 1.41, -.57, .72)) for z in shoulder_stations])
    windows = windows.union(slots)
    joinery = joinery.union(saddles).difference(windows)
    main = land.union(joinery).difference(windows)
    layers = [(main, .95), (sockets.difference(windows), .18), (treads.difference(windows), .60)]
    return layers, motifs, joinery, main


def panel():
    """The complete panel cut from a single height field, with joined live relief."""
    layers, motifs, joinery, main = compose(placements(), range(5), (REPEAT, 2 * REPEAT),
                                           (0., REPEAT, 2 * REPEAT))
    trim = [(paired(affinity.translate(shape, 6.5, 0)), level) for shape, level in border_layers(PANEL_HEIGHT)]
    return [*layers, *trim], motifs, joinery, main


def pipal():
    # Figure 34 shows a narrow recurving waist beneath a wide leaf canopy.
    shell = variable_band((.24, .49, .48, .34), (-.40, .34),
                          ((-.90, .63), (-.45, 1.30), (-1.37, 2.47)),
                          ((-2.20, 3.58), (-1.58, 4.05), (-.78, 4.17)),
                          ((-.31, 4.20), (-.18, 4.50), (-.12, 4.57)))
    tendril = variable_band((.20, .32, .50, .18), (-.61, .30),
                             ((-.45, .69), (-.25, 1.20), (-.48, 1.80)),
                             ((-.84, 2.43), (-1.12, 3.06), (-.64, 3.13)),
                             ((-.36, 3.20), (-.27, 3.01), (-.36, 2.80)))
    flank = closed((-2.02, .15), ((-2.18, .70), (-2.03, 1.31), (-1.79, 1.48)),
                   ((-2.27, 1.54), (-2.04, 2.14), (-1.83, 2.17)),
                   ((-2.06, 2.39), (-1.77, 2.67), (-1.54, 2.43)),
                   ((-1.18, 1.74), (-.58, .89), (-1.00, .30)),
                   ((-1.16, .08), (-1.62, .12), (-2.02, .15)))
    crown = closed((0, 5.38), ((-.44, 5.38), (-.62, 5.20), (-.48, 5.02)),
                   ((-.86, 5.17), (-.95, 4.76), (-.65, 4.63)),
                   ((-.97, 4.55), (-.84, 4.27), (-.50, 4.38)),
                   ((-.27, 4.39), (-.10, 4.19), (0, 4.06)),
                   ((.14, 4.57), (.17, 5.02), (0, 5.38)))
    pendant = closed((0, 4.22), ((-.43, 3.91), (-.74, 3.61), (-.39, 3.28)),
                     ((-.19, 3.02), (-.07, 2.79), (0, 2.47)),
                     ((.17, 2.98), (.12, 3.87), (0, 4.22)))
    bud = closed((0, 1.54), ((-.13, 1.23), (-.49, .73), (-.33, .49)),
                 ((-.24, .33), (-.14, .27), (0, .22)), ((.11, .69), (.10, 1.21), (0, 1.54)))
    side_cuts = union_all((curl(-1.73, .53, 1.90, 1.85), curl(-1.17, 3.39, -1.06, .93),
                           curl(-.03, 3.20, -1.01, 1.16), curl(-.36, 4.65, -1.20, .92),
                           curl(-.16, 5.02, -.69, .51), curl(-.10, .56, -.71, .51),
                           curl(-.35, 2.67, .76, .69)))
    sill = box(-2.08, .10, 2.08, .34)
    bridge = variable_band((.14, .19), (-.54, 4.51), ((-.30, 4.40), (-.14, 4.48), (0, 4.50)))
    land = paired(union_all((shell, tendril, flank, crown, pendant, bud, bridge))).union(sill)
    return Carving(land, paired(side_cuts), ((paired(shell.union(bridge)), 1.),))
