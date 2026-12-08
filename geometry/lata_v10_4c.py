"""One cardinal latā test strip in the archived east-face coordinate system."""

from dataclasses import dataclass

import numpy as np
from scipy.integrate import cumulative_trapezoid
from shapely import affinity
from shapely.geometry import Polygon

from bijamandal_v10_0_access import EXTRA
from bijamandal_v10_2_hypotheses import LATA_BOTTOM
from bijamandal_v9_7_latas import MAH, MAZ, N
from gavaksha_v10_4 import BACKING, BORDER_WIDTH, FIELD_WIDTH, REPEAT, border_layers, relief_grid, stone_mesh
from gavaksha_v10_4b import BEVEL, DEPTH, compose, paired

MAHA_TOP = MAZ + MAH + EXTRA
FACE_WIDTH = 2.72  # Metres at taper = 1, as used in the archived ornament mapping.
OUTER_EDGE = FIELD_WIDTH / 2 + BORDER_WIDTH
METRES_PER_UNIT = FACE_WIDTH / (2 * OUTER_EDGE)
STRATEGIES = ("constant", "diminishing")
DETAIL = 112  # Phase subdivisions per repeat for the short high-resolution studies.
STANDARD = 64
WEB = 48


def smooth(value):
    t = np.clip(value, 0, 1)
    return t * t * (3 - 2 * t)


def periodic_layers():
    # The buffer rows ensure the distance field at either side of the period cut
    # includes the same neighbouring motifs. No completed panel meshes are reused.
    stations = np.arange(-8., 13., REPEAT)
    layout = []
    for row in stations:
        layout.extend((("complete", 0., row), ("left partial", -4., row), ("right partial", 4., row),
                       ("left partial", -2., row + 2.), ("right partial", 2., row + 2.)))
    layers, _, _, _ = compose(layout, range(-4, 7), stations, stations)
    strips = [(paired(affinity.translate(shape, FIELD_WIDTH / 2 + BORDER_WIDTH / 2, -8)), level)
              for shape, level in border_layers(24)[:2]]
    return [(shape, level / .95) for shape, level in [*layers, *strips]]


class Ornament:
    """Periodic relief sampled from the curve envelopes and recesses of v10.4b."""

    def __init__(self, subdivisions, layers):
        sample = REPEAT / subdivisions
        self.x, phase, relief = relief_grid(layers, (-OUTER_EDGE, -4., OUTER_EDGE, 8.),
                                           DEPTH, sample, bevel_width=BEVEL)
        # Use exact period nodes. Rounding in the rasterizer can perturb a few
        # subpixel edges at the two copies; fold them onto the same phase values.
        self.phase = np.linspace(0, REPEAT, subdivisions + 1)
        self.relief = np.stack([np.interp(self.phase, phase, column) for column in relief.T], axis=1)
        self.period_edge_delta_u = float(np.max(np.abs(self.relief[0] - self.relief[-1])))
        self.relief[[0, -1], :] = (self.relief[0] + self.relief[-1]) / 2

    def sample(self, phase):
        index = np.mod(np.asarray(phase), REPEAT) * (len(self.phase) - 1) / REPEAT
        whole = np.floor(index).astype(int)
        blend = (index - whole)[..., None]
        return (1 - blend) * self.relief[whole] + blend * self.relief[whole + 1]


@dataclass(frozen=True)
class Pitch:
    strategy: str
    bottom: float
    top: float
    repeats: int
    elevations: np.ndarray
    phases: np.ndarray

    @classmethod
    def for_elevation(cls, elevation, strategy, *, repeats=None):
        if strategy not in STRATEGIES:
            raise ValueError(f"Unknown pitch strategy {strategy!r}")
        low, high = MAHA_TOP + .23, elevation.tower_top - .28
        if repeats is None:
            repeats = 3 * round(N * len(elevation.tier_units) / 6)
        if repeats < 1 or not isinstance(repeats, int):
            raise ValueError("Repeat count must be a positive integer.")
        z = np.linspace(low, high, 8193)
        weights = np.ones_like(z) if strategy == "constant" else 1 / elevation.taper(z)
        integral = cumulative_trapezoid(weights, z, initial=0)
        phase = (integral / integral[-1]) * repeats * REPEAT
        return cls(strategy, low, high, repeats, z, phase)

    def at(self, z):
        return np.interp(z, self.elevations, self.phases)

    def height(self, phase):
        return np.interp(phase, self.phases, self.elevations)


@dataclass
class Strip:
    z: np.ndarray
    tangential: np.ndarray
    front: np.ndarray
    back: np.ndarray
    unit: np.ndarray
    datum: np.ndarray

    def mesh(self):
        # Reuse the v10.4b closed height-field topology. Local x is replaced
        # with -tangential and local +y becomes the native outward radial axis.
        topology = stone_mesh(self.tangential[0], self.z, self.front)
        surface = np.stack((self.front, self.tangential, np.broadcast_to(self.z[:, None], self.front.shape)), axis=-1)
        ids = np.arange(self.front.size).reshape(self.front.shape)
        edge = np.concatenate((ids[0, :-1], ids[:-1, -1], ids[-1, :0:-1], ids[:0:-1, 0]))
        lower = surface.reshape(-1, 3)[edge].copy()
        lower[:, 0] = np.broadcast_to(self.back[:, None], self.front.shape).ravel()[edge]
        # The rear surface follows the retreat. Each row has constant radial
        # depth, so its planar strip needs only two triangles away from the caps.
        rear = np.empty_like(ids)
        rear.ravel()[edge] = self.front.size + np.arange(len(edge))
        left, right = rear[:, 0], rear[:, -1]
        inside = np.concatenate((np.column_stack((left[1:-2], right[1:-2], right[2:-1])),
                                 np.column_stack((left[1:-2], right[2:-1], left[2:-1]))))
        bottom = np.column_stack((rear[0, :-1], rear[0, 1:], np.full(rear.shape[1] - 1, right[1])))
        top = np.column_stack((np.full(rear.shape[1] - 1, left[-2]), rear[-1, 1:], rear[-1, :-1]))
        corners = [[left[0], right[1], left[1]], [left[-2], right[-2], right[-1]]]
        front_count = (len(self.z) - 1) * (self.front.shape[1] - 1) * 2
        front_walls = topology.faces[:front_count + 2 * len(edge)]
        topology.vertices = np.vstack((surface.reshape(-1, 3), lower))
        topology.faces = np.vstack((front_walls, inside, bottom, top, corners))
        topology.visual.face_colors = [190, 160, 122, 255]
        return topology

    def footprint(self, z):
        """Exact section of the triangulated height field, including cell diagonals."""
        low = int(np.clip(np.searchsorted(self.z, z, side="right") - 1, 0, len(self.z) - 2))
        t = (z - self.z[low]) / (self.z[low + 1] - self.z[low])
        a = np.c_[self.front[low], self.tangential[low]]
        b = np.c_[self.front[low + 1], self.tangential[low + 1]]
        axials = (1 - t) * a + t * b
        diagonal = (1 - t) * a[:-1] + t * b[1:]
        front = np.empty((len(a) * 2 - 1, 2))
        front[::2], front[1::2] = axials, diagonal
        back = (1 - t) * self.back[low] + t * self.back[low + 1]
        return Polygon(np.vstack((front, [back, front[-1, 1]], [back, front[0, 1]])))

    def front_at(self, z, tangential):
        section = np.asarray(self.footprint(z).exterior.coords)[:-3]
        return np.interp(tangential, section[::-1, 1], section[::-1, 0])


def strip(elevation, pitch, radius, ornament, tier_planes, bounds=None):
    count = len(ornament.phase) - 1
    low, high = (LATA_BOTTOM, elevation.tower_top) if bounds is None else bounds
    ornamental_rows = pitch.height(np.linspace(0, REPEAT * pitch.repeats, pitch.repeats * count + 1))
    collars = np.r_[np.linspace(LATA_BOTTOM, pitch.bottom, 29), np.linspace(pitch.top, elevation.tower_top, 17), MAHA_TOP]
    schedule = np.sort(np.r_[low, high, ornamental_rows, collars, tier_planes])
    internal = schedule[(schedule > low + 1e-8) & (schedule < high - 1e-8)]
    z = np.r_[low, internal[np.r_[True, np.diff(internal) > 1e-8]] if len(internal) else [], high]
    phase = pitch.at(z)
    factor = elevation.taper(z)
    unit = factor * METRES_PER_UNIT
    tangential = -unit[:, None] * ornament.x
    face = radius * factor
    # Sink the foot into the retained mahānāsī seat, then emerge above its cap.
    emergence = smooth((z - MAHA_TOP) / (pitch.bottom - MAHA_TOP))
    datum = face + factor * (-.045 + .060 * emergence)
    profile = ornament.sample(phase)
    easing = smooth(phase / .26) * smooth((pitch.repeats * REPEAT - phase) / .26)
    profile *= easing[:, None]
    # Small transverse courses close the ornamental phase at the base and head.
    # The top bearing itself returns to the recess datum under the old vedī.
    foot = np.maximum(0., 1 - np.abs(z - (MAHA_TOP + .135)) / .072)
    head = np.maximum(0., 1 - np.abs(z - (pitch.top + .105)) / .084)
    across = smooth((OUTER_EDGE - np.abs(ornament.x)) / .35)
    profile = np.maximum(profile, (.16 * foot + .17 * head)[:, None] * across)
    front = datum[:, None] + profile * unit[:, None]
    return Strip(z, tangential, front, datum - BACKING * unit, unit, datum)
