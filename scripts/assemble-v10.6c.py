"""Assemble the v10.6c render plates and sections from the local review exports."""

import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.font_manager import findfont
from matplotlib.lines import Line2D
from matplotlib.collections import LineCollection
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps
import trimesh as tm

PAPER, INK, EDGE, ACCENT = "#f5efe4", "#392d24", "#c5b6a3", "#963e27"
ROLES = [("karna", "Karṇa", 55), ("pratiratha", "Pratiratha", 35)]


def font(size, serif=False):
    return ImageFont.truetype(findfont("DejaVu Serif" if serif else "DejaVu Sans"), size)


def plate(title, heading, cells, directory, name, *, size):
    width, height = size
    margin, gap, top = 34, 16, 115
    card = Image.new("RGB", (2*margin+len(cells[0])*(width+gap)-gap, top+len(cells)*(height+43)+28), PAPER)
    draw = ImageDraw.Draw(card)
    draw.text((margin, 18), title, fill=INK, font=font(35, True))
    draw.text((margin, 66), heading, fill=INK, font=font(18))
    for row, columns in enumerate(cells):
        for col, (label, capture, crop) in enumerate(columns):
            x, y = margin + col*(width+gap), top + row*(height+43)
            draw.text((x, y), label, fill=INK, font=font(17, True))
            image = Image.open(directory/(capture+".png")).convert("RGB")
            if crop:
                image = image.crop(crop)
            card.paste(ImageOps.pad(image, (width, height), Image.Resampling.LANCZOS, color="#eee9df"), (x, y+27))
            draw.rectangle((x, y+27, x+width-1, y+height+26), outline=EDGE)
    card.save(name, quality=93, method=5)


def quadrant_targets(captures, views):
    origin = np.array([8.9, 16.7, -8.9])
    direction = np.array([1., .30, -.82])
    direction /= np.linalg.norm(direction)
    across = np.cross([0, 1., 0], direction)
    across /= np.linalg.norm(across)
    up = np.cross(direction, across)
    filename = captures/"quadrant-trial-quadrant-oblique-clay-diffuse.png"
    preview = Image.open(filename).convert("RGB")
    draw = ImageDraw.Draw(preview)
    for role, label, leader in [("karna", "Karṇa · 55%", (533, 84)),
                                ("pratiratha", "Pratiratha · 35%", (205, 108))]:
        delta = np.asarray(views[role]["waist"])-origin
        px = preview.width/2 + (delta@across)*preview.height/20.0
        py = preview.height/2 - (delta@up)*preview.height/20.0
        x, y = leader
        draw.line((x, y+24, px, py), fill=ACCENT, width=3)
        draw.ellipse((px-5, py-5, px+5, py+5), fill=ACCENT, outline=PAPER)
        draw.text(leader, label, fill=INK, font=font(20), stroke_width=2, stroke_fill=PAPER)
    preview.save(captures/"quadrant-annotated.png")


def section_fig(directory, views, file):
    palette = {"recess-back": "#39747b", "niche": "#a26042", "shaft": "#575050",
               "waist": "#905382", "pediment": "#b28348", "colonnette": "#5c6f47"}
    fig, axes = plt.subplots(2, 2, figsize=(9.4, 9.6), constrained_layout=True, facecolor=PAPER)
    fig.suptitle("Niche sections · actual exported triangles", fontsize=20, color=INK)
    for row, (role, label, width) in enumerate(ROLES):
        scene = tm.load(directory/f"{role}-{width}.glb", force="scene")
        centre = np.array(views[role]["centre"])
        face = np.array(views[role]["normal"])
        across = np.array(views[role]["across"])
        up = np.array([0, 1., 0])
        for col, (normal, base, x, y) in enumerate([
                (up, centre-(.50-.28)*9.10316*up, across, face),
                (across, centre, face, up)]):
            ax = axes[row, col]
            for node in scene.graph.nodes_geometry:
                pose, name = scene.graph[node]
                mesh = scene.geometry[name].copy().apply_transform(pose)
                cut = tm.intersections.mesh_plane(mesh, normal, base)
                if not len(cut):
                    continue
                category = next((key for key in palette if f"-{key}" in node), "shaft")
                delta = cut-base
                ax.add_collection(LineCollection(np.stack((delta@x, delta@y), axis=-1),
                                                 colors=palette[category], linewidths=1.2))
            ax.autoscale()
            ax.axvline(0, color=EDGE, lw=.55)
            ax.axhline(0, color=EDGE, lw=.55)
            ax.set(facecolor=PAPER, title=f"{label} · " + ("horizontal through recess" if col == 0 else "vertical at centre"),
                   xlabel="Across face (m)" if col == 0 else "Outward (m)",
                   ylabel="Outward (m)" if col == 0 else "Above bay centre (m)")
            if col == 0:
                ax.set_box_aspect(.40)
                ax.set(xlim=(-.60, .60), ylim=(-.10, .16))
                ax.text(.02, .92, "Depth scale exaggerated", transform=ax.transAxes,
                        fontsize=8, color=INK)
            else:
                ax.set_box_aspect(1.0)
                ax.set(xlim=(-.14, .19), ylim=(-4.65, 4.65), xticks=(-.10, .00, .10))
                ax.text(.02, .025, "Depth scale exaggerated", transform=ax.transAxes,
                        fontsize=8, color=INK)
    fig.legend(handles=[Line2D([], [], lw=2, color=value, label=key) for key,value in palette.items()],
               loc="outside lower center", ncols=len(palette), fontsize=9, frameon=False)
    fig.savefig(file, dpi=142, facecolor=PAPER)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path, help="Directory containing geometry, captures and views.json")
    parser.add_argument("figures", type=Path)
    args = parser.parse_args()
    args.figures.mkdir(parents=True, exist_ok=True)
    captures = args.study/"captures"
    views = json.loads((args.study/"views.json").read_text())
    quadrant_targets(captures, views)
    wide = (0, 0, 900, 720)
    slim = (270, 0, 630, 720)
    waist = (210, 80, 690, 640)
    width_cells = [[(f"{label} · {width}%", f"{role}-{width}-waist-clay-oblique", waist)
                    for width in (35, 55, 75)] for role, label, _ in ROLES]
    plate("Pipal waist · 35%, 55% and 75% of the usable face",
          "Matched normal views in clay · only the leaf width and proportional leaf height vary",
          width_cells, captures, args.figures/"v10.6c-waist-trials.webp", size=(415, 484))
    cells = [
        [(f"{label} · {angle}", f"{role}-{suffix or width}-{angle}-clay-diffuse", slim)
         for role, label, width in ROLES for angle in ("front", "oblique")]
        for suffix in ("", "niche")]
    plate("Isolated pilasters and complete niches", "Upper row · pilasters    /    Lower row · niche assemblies at a closer matched scale",
          cells, captures, args.figures/"v10.6c-isolated.webp", size=(276, 552))
    cells = [
        [("Retained elevation", "quadrant-retained-quadrant-east-clay-diffuse", wide),
         ("Trial elevation", "quadrant-trial-quadrant-east-clay-diffuse", wide)],
        [("Retained oblique", "quadrant-retained-quadrant-oblique-clay-diffuse", wide),
         ("Trial oblique", "quadrant-annotated", wide)]]
    plate("East–north quadrant · retained wall and two trial bays", "Matched orthographic cameras in diffuse daylight",
          cells, captures, args.figures/"v10.6c-quadrant.webp", size=(625, 500))
    columns = [("Clay · diffuse","clay","diffuse"), ("Clay · oblique","clay","oblique"),
               ("Weathered sandstone · diffuse","weathered","diffuse"),
               ("Weathered sandstone · oblique","weathered","oblique")]
    cells = [[(label, f"quadrant-trial-quadrant-oblique-{material}-{light}", wide) for label, material, light in columns]]
    for role, _, _ in ROLES:
        cells.append([("", f"{role}-niche-oblique-{material}-{light}", (240, 0, 660, 720))
                      for _, material, light in columns])
    plate("Daylight and material comparison", "Quadrant, karṇa niche and pratiratha niche · the released sandstone maps",
          cells, captures, args.figures/"v10.6c-daylight.webp", size=(390, 364))
    section_fig(args.study, views, args.figures/"v10.6c-sections.png")


if __name__ == "__main__":
    main()
