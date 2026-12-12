"""Matched orthographic renders from the released and review web geometry."""
import argparse
from pathlib import Path

import numpy as np
import trimesh as tm
from PIL import Image, ImageDraw

from render_kutastambha_v10_3 import FRONT, LINE, MUTED, PAPER, font, render, title
from study_v10_8a_first_bhumi import placed_mesh

OBLIQUE = (.65, 1, .25)
HEIGHTS = {'h1': 82.49, 'h2': 85.76, 'h3': 96.29}
PANEL = (402, 490)


def move_to_plane(point, view):
    d = np.asarray(view)/np.linalg.norm(view)
    right = np.cross(d, (0, 0, 1))
    right /= np.linalg.norm(right)
    return np.asarray(point) @ np.array([right, np.cross(right, d)]).T


def focus(mesh, low, high):
    triangles = mesh.triangles[:, :, 2]
    selected = np.flatnonzero((triangles.max(axis=1) >= low) & (triangles.min(axis=1) <= high))
    return mesh.submesh([selected], append=True, repair=False)


def captures(path, height):
    scene = tm.load(path, force='scene', process=False)
    # Keep inherited material colours where the export provides them. The
    # normalized clay tone makes different mesh budgets comparable.
    meshes = [placed_mesh(scene, name) for name in scene.graph.nodes_geometry]
    whole = tm.util.concatenate(meshes)
    del meshes, scene
    first = focus(whole, 16, 36)
    summit = focus(whole, height - 29, height + .01)
    profiles = [
        (whole, PANEL, 4.20, (0, 0, 49), (0, 0, 49)),
        (first, (402, 350), 20, (10, 10, 25.4), (12, 12, 26.6)),
        (summit, (402, 350), 12, (0, 0, height-8.9), (0, 0, height-8.9)),
    ]
    return [[render(mesh, view, size, scale, move_to_plane(point, view), ambient=.63)
             for view, point in zip((FRONT, OBLIQUE),(front, oblique))]
            for mesh, size, scale, front, oblique in profiles]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('working', type=Path)
    parser.add_argument('baseline_study', type=Path)
    args = parser.parse_args()
    for h, height in HEIGHTS.items():
        old = captures(args.baseline_study/f'decoded-v10.6e-{h}.glb', height)
        new = captures(args.working/f'decoded-v10.8d-{h}.glb', height)
        page = Image.new('RGB', (1698, 1475), PAPER)
        draw = ImageDraw.Draw(page)
        title(draw, f'Bijamaṇḍal {h.upper()} · {height:.2f} m',
              'v10.6e and v10.8d at matched scales · Exported web geometry')
        headings = ('Full elevation and oblique', 'First-bhūmi roof and canopy', 'Summit crown and vedī')
        for row, (legacy, revised) in enumerate(zip(old, new)):
            y = (169, 705, 1099)[row]
            draw.text((36, y-26), headings[row], font=font(17, weight='bold'), fill=MUTED)
            for col, (label, photo) in enumerate(zip(
                ('v10.6e · Front', 'v10.8d · Front', 'v10.6e · Oblique', 'v10.8d · Oblique'),
                (legacy[0], revised[0], legacy[1], revised[1]),
            )):
                x = 36 + col*410
                page.paste(photo, (x, y))
                draw.rectangle((x, y, x+photo.width-1, y+photo.height-1), outline=LINE)
                draw.text((x+11, y+10), label, font=font(15), fill=MUTED)
        page.save(args.working/f'matched-{h}.png', optimize=True)
        print(h, flush=True)


if __name__ == '__main__':
    main()
