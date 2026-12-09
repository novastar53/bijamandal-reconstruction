"""Matched orthographic review plates made from the generated stone meshes."""

import numpy as np
import trimesh
from matplotlib import font_manager
from PIL import Image, ImageDraw, ImageFont

from kutastambha_v2 import raster

PAPER = "#f5f0e7"
INK = "#352a20"
MUTED = "#655845"
LINE = "#d6cabb"
BACK = (248, 244, 235)
FRONT = (0, 1, 0)
SIDE = (1, 0, 0)
OBLIQUE = (.70, 1, .42)
QUADRANT_VIEW = (.87, 1, .32)


def font(size, serif=False, weight="normal"):
    family = "DejaVu Serif" if serif else "DejaVu Sans"
    path = font_manager.findfont(font_manager.FontProperties(family=family, weight=weight))
    return ImageFont.truetype(path, size)


def project(mesh, direction):
    view = np.asarray(direction, dtype=float)
    view /= np.linalg.norm(view)
    right = np.cross(view, (0, 0, 1))
    right /= np.linalg.norm(right)
    up = np.cross(right, view)
    return mesh.vertices @ np.array([right, up, view]).T, view


def render(mesh, direction, size, scale, origin=None, *, light_direction=None, ambient=.51):
    width, height = size
    projected, view = project(mesh, direction)
    lo, hi = projected[:, :2].min(axis=0), projected[:, :2].max(axis=0)
    xy = origin if origin is not None else (lo + hi) / 2
    pixels = projected[:, :2].copy()
    pixels[:, 0] = (pixels[:, 0] - xy[0]) * scale + width / 2
    pixels[:, 1] = -(pixels[:, 1] - xy[1]) * scale + height / 2
    normals = mesh.face_normals
    visible = np.flatnonzero(normals @ view > 1e-8)
    key = view * .42 + np.array([-.48, .22, .89]) if light_direction is None else np.array(light_direction, dtype=float)
    key /= np.linalg.norm(key)
    light = ambient + (1 - ambient) * np.clip(normals @ key, 0, 1)
    colors = np.clip(mesh.visual.face_colors[:, :3] * light[:, None], 0, 255).astype(np.uint8)
    canvas = np.full((height, width, 3), BACK, dtype=np.uint8)
    return Image.fromarray(raster(pixels, projected[:, 2].copy(), mesh.faces, colors, visible, canvas))


def title(draw, name, subtitle):
    draw.text((52, 30), name, font=font(39, serif=True), fill=INK)
    draw.text((54, 87), subtitle, font=font(19), fill=MUTED)


def isolated_plate(components, destination, *, version="v10.3", notes=None):
    width, height, gap = 1340, 1130, 16
    photo_w, photo_h = 397, 408
    plate = Image.new("RGB", (width, height), PAPER)
    draw = ImageDraw.Draw(plate)
    title(draw, "Kūṭastambha component study", f"Bijamaṇḍal {version} · Isolated stone studies at equal height")
    rows = [
        ("principal", "Principal kūṭastambha", "Three roof registers · paired pavilions · ribbed crest"),
        ("nandi", "Embedded nandī", "Two roof registers · shallow frontal pavilions · broad rear seat"),
    ]
    for row, (kind, heading, note) in enumerate(rows):
        mesh = trimesh.util.concatenate(list(components[kind].values()))
        y = 183 + row * 468
        draw.text((53, y - 41), heading, font=font(23, serif=True), fill=INK)
        draw.text((1282, y - 31), notes[kind] if notes else note, anchor="ra", font=font(16), fill=MUTED)
        for i, (label, view) in enumerate([("Front", FRONT), ("Side", SIDE), ("Oblique", OBLIQUE)]):
            x = 52 + i * (photo_w + gap)
            panel = render(mesh, view, (photo_w, photo_h), 338)
            plate.paste(panel, (x, y))
            draw.rectangle((x, y, x + photo_w - 1, y + photo_h - 1), outline=LINE)
            draw.text((x + 14, y + 12), label, font=font(16, weight="bold"), fill=MUTED)
            if i == 0 and kind == "principal":
                for level in (.07, .42, .50):
                    py = y + photo_h / 2 + (0.5 - level) * 338
                    draw.line((x + 274, py, x + 290, py), fill=LINE, width=2)
                for level, text in [(.75, "Roof · 50%"), (.245, "Shaft · 35%")]:
                    py = y + photo_h / 2 + (0.5 - level) * 338
                    draw.text((x + 296, py), text, font=font(12), anchor="lm", fill=MUTED)
    draw.text((54, 1082), "Principal mouldings total 15%, split between the plinth and capital.",
              font=font(16), fill=MUTED)
    plate.save(destination, optimize=True)


def quadrant_plate(models, destination, *, subtitle=None):
    panel_w, panel_h = (635 if len(models) == 2 else 419), 510
    plate = Image.new("RGB", (1370, 720), PAPER)
    draw = ImageDraw.Draw(plate)
    title(draw, "Northeast quadrant comparison" if subtitle else "Two bhūmis in the northeast quadrant",
          subtitle or "Bijamaṇḍal v10.3 · Bhūmis 6–7 · Oblique orthographic views at the same scale")
    direction = QUADRANT_VIEW
    projections = [project(mesh, direction)[0][:, :2] for _, _, mesh in models]
    lo = np.min([vertices.min(axis=0) for vertices in projections], axis=0)
    hi = np.max([vertices.max(axis=0) for vertices in projections], axis=0)
    origin = (lo + hi) / 2
    scale = min((panel_w - 28) / (hi[0] - lo[0]), (panel_h - 55) / (hi[1] - lo[1]))
    for i, (label, detail, mesh) in enumerate(models):
        x = 43 + i * (panel_w + 13)
        y = 140
        plate.paste(render(mesh, direction, (panel_w, panel_h), scale, origin), (x, y))
        draw.rectangle((x, y, x + panel_w - 1, y + panel_h - 1), outline=LINE)
        draw.text((x + 11, y + 12), label, font=font(17, weight="bold"), fill=INK)
        draw.text((x + 3, y + panel_h + 16), detail, font=font(15), fill=MUTED)
    plate.save(destination, optimize=True)
