"""Controlled v10.5c aperture trials inside the accepted east cardinal shrine."""

from dataclasses import dataclass

import numpy as np
from shapely import get_parts, union_all
from shapely.geometry import LineString, box

from gavaksha_v10_4b import closed
from mahanasi_v10_5 import cup, disk, outline as accepted_outline, stone
from mahanasi_v10_5b import (APERTURE_CENTRE, APERTURE_RX, APERTURE_RZ, CUP_LIP, DEEP_RECESS, RECESS, RIM,
                           archivolt, components as accepted_components, onion_frame, vine_scroll)
from study_v10_5_mahanasi import BOTTOM, MAH, MAW
from verify_v10_5b_mahanasi import BOWL, THROAT, exterior_air, protected_air


@dataclass(frozen=True)
class Aperture:
    name: str
    rx: float
    rz: float
    crown: float
    roll_scale: float = 1.

    @property
    def centre(self):
        return (0., self.crown - self.rz)

    @property
    def oval(self):
        return disk(*self.centre, self.rx, self.rz)

    @property
    def throat(self):
        half_width = .086 * self.rx / APERTURE_RX
        # The upper corners lie inside the oval. The threshold shares the control sill.
        merge = self.centre[1] - .85*self.rz
        return box(-half_width, .147, half_width, merge)

    @property
    def outline(self):
        if self.name == "A":
            return accepted_outline()[1]
        return self.oval.union(self.throat)

    def air(self, z, bowl_and_throat):
        if self.name == "A":
            return protected_air(z, bowl_and_throat)
        level = (z - BOTTOM)/MAH
        cut = self.outline.intersection(LineString([(-1., level), (1., level)]))
        width = cut.bounds[2] if not cut.is_empty else 0.
        within_oval = abs(level - self.centre[1]) < self.rz
        return exterior_air(z, bowl_and_throat, width, within_oval)


APERTURES = (
    Aperture("A", APERTURE_RX, APERTURE_RZ, APERTURE_CENTRE[1] + APERTURE_RZ),
    Aperture("B", .180, 2.01/(2*MAH), .595, .77),
    Aperture("C", .140, 1.57/(2*MAH), .510, .75),
)
APERTURE_COMPONENTS = {BOWL, THROAT, "bowl bedding", "onion gable", "outer onion roll", "concentric archivolts", "annulus vine"}


def foliated_annulus(aperture, surround):
    """A rooted vine with tapered spirals, pointed leaves and small raised ribs."""
    centre = np.asarray(aperture.centre)
    outer = surround.buffer(-.025)
    rx = aperture.rx + .118*aperture.roll_scale
    rz = aperture.rz + .118*aperture.roll_scale

    def station(angle):
        direction = np.array([np.sin(angle), np.cos(angle)])
        run = LineString([centre, centre + direction])
        outside = np.linalg.norm(np.asarray(outer.intersection(run).coords[-1]) - centre)
        inside = 1 / np.linalg.norm(direction / [rx, rz])
        return centre + (inside + .53*(outside - inside))*direction, outside - inside

    angles = np.linspace(-2.34, 2.34, 221)
    root = [station(angle)[0] for angle in angles]
    stem = LineString(root).buffer(.0058)
    carving, ribs = [stem], []
    for i, angle in enumerate(np.linspace(-2.20, 2.20, 17)):
        start, field_width = station(angle)
        radial = np.array([np.sin(angle), np.cos(angle)])
        tangent = np.array([np.cos(angle), -np.sin(angle)])
        sign = 1 if i % 2 else -1
        scale = np.clip(field_width*.33, .016, .043)
        scroll_centre = start + sign*.82*scale*radial + .53*scale*tangent
        t = np.linspace(0, 1.68*np.pi, 57)
        swirl = scroll_centre + (scale*(1-.82*t/t[-1]))[:, None]*(
            -sign*np.cos(t)[:, None]*radial + np.sin(t)[:, None]*tangent)
        carving.append(LineString(np.vstack((start, swirl))).buffer(.0046))
        offset = start - sign*scale*.31*radial
        tip = start - sign*scale*1.18*radial - scale*.68*tangent
        shoulder = offset - scale*.16*tangent
        leaf = closed(tuple(start), (tuple(shoulder + .52*scale*tangent), tuple(tip + .65*scale*tangent), tuple(tip)),
                      (tuple(tip + .33*scale*radial), tuple(shoulder - .49*scale*tangent), tuple(start)))
        carving.append(leaf)
        ribs.append(LineString([start, .40*offset + .60*tip, tip]).buffer(.0023))
    # A palmette occupies the wider field between the arch crown and axial neck.
    stem_top, space = station(0.)
    for side in (-1, 1):
        for lift, reach in ((.48, .032), (.64, .016)):
            tip = stem_top + (side*reach, space*lift)
            root = stem_top + (side*.008, -.006)
            lobe = closed(tuple(root), (tuple(root + (side*.014, .014)), tuple(tip + (side*.014, -.009)), tuple(tip)),
                          (tuple(tip + (-side*.007, -.018)), tuple(root + (-side*.017, .014)), tuple(root)))
            carving.append(lobe)
    field = surround.buffer(-.018).difference(aperture.outline.buffer(.011))
    clipped = union_all([*carving, *ribs]).intersection(field).buffer(.00018).buffer(-.00018).simplify(.00010)
    positive = max(get_parts(clipped), key=lambda part: part.intersection(stem).area)
    # Drop small, severed tips where a curled return meets the outer boundary.
    assert positive.area >= .98*clipped.area
    accents = union_all(ribs).intersection(positive)
    accents = accents.buffer(-.00012).simplify(.00008)
    return positive, accents


def components(aperture, accepted):
    if aperture.name == "A":
        return accepted
    surround = onion_frame()
    opening = aperture.outline
    foliage, veins = foliated_annulus(aperture, surround)
    edge = surround.difference(surround.buffer(-.013)).difference(opening)
    return {**accepted,
            "onion gable": stone(surround.difference(opening), -.073, .102),
            "outer onion roll": stone(edge, .087, .117, RIM),
            "concentric archivolts": archivolt(centre=aperture.centre, rx=aperture.rx,
                                              rz=aperture.rz, offset_scale=aperture.roll_scale),
            "annulus vine": stone(foliage, .099, .139, RIM),
            "leaf ribs": stone(veins, .132, .145, RIM),
            BOWL: cup(aperture.oval, DEEP_RECESS, centre=aperture.centre),
            THROAT: stone(aperture.throat, CUP_LIP - DEEP_RECESS - .039, CUP_LIP - .82*DEEP_RECESS, RECESS),
            "bowl bedding": stone(disk(*aperture.centre, aperture.rx + .015, aperture.rz + .015), -.117, -.053, RECESS)}


def dimensions(aperture):
    surround = onion_frame()
    available = surround.difference(aperture.outline).area
    carving = vine_scroll() if aperture.name == "A" else foliated_annulus(aperture, surround)[0]
    return {"width_u": 2*aperture.rx, "width_m": 2*aperture.rx*MAW,
            "oval_height_u": 2*aperture.rz, "oval_height_m": 2*aperture.rz*MAH,
            "centre_u": aperture.centre[1], "crown_u": aperture.crown,
            "bottom_of_oval_u": aperture.crown - 2*aperture.rz,
            "aperture_and_throat_area_u2": aperture.outline.area,
            "available_gable_stone_u2": available, "foliate_plan_area_u2": carving.area,
            "depth_to_width": DEEP_RECESS/(2*aperture.rx)}
