"""Horizontal stone sections for the v10.3b review, read directly from triangle cuts."""

import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.ticker import MultipleLocator
from shapely.plotting import patch_from_polygon

PAPER = "#f5f0e7"
CORE = "#dacdb9"
EMBEDDED = "#917761"
PRINCIPAL = "#bd7448"
NANDI = "#228284"
EDGE = "#554434"


def draw_geometry(axes, geom, color, edge=EDGE, width=.75):
    if geom.is_empty:
        return
    if geom.geom_type == "Polygon":
        axes.add_patch(patch_from_polygon(geom, facecolor=color, edgecolor=edge, linewidth=width))
    else:
        for part in geom.geoms:
            if part.geom_type in {"Polygon", "MultiPolygon", "GeometryCollection"}:
                draw_geometry(axes, part, color, edge, width)


def section_plate(sections, destination, *, hypothesis, bhumi):
    fig, panels = plt.subplots(2, 3, figsize=(14.4, 9.8), facecolor=PAPER,
                               sharex=True, sharey=True)
    fig.subplots_adjust(left=.07, right=.98, top=.84, bottom=.12, wspace=.15, hspace=.34)
    fig.text(.07, .97, "Horizontal sections through the miniature shrines",
             fontsize=23, family="DejaVu Serif", color=EDGE, va="top")
    fig.text(.07, .918, f"{hypothesis} · Northeast quadrant · Bhūmi {bhumi} · Actual stone cut by the same two planes",
             fontsize=12, color=EDGE, va="top")
    bounds = [
        footprint.bounds
        for _, _, _, comparative in sections
        for components in comparative.values()
        for _, embedded, exposed in components.values()
        for footprint in (embedded, exposed)
        if not footprint.is_empty
    ]
    left, bottom, right, top = zip(*bounds)
    limits = (min(left) - .8, max(right) + .8, min(bottom) - .8, max(top) + .8)
    for row, (label, z, core, comparative) in enumerate(sections):
        for col, (version, components) in enumerate(comparative.items()):
            ax = panels[row, col]
            ax.set_facecolor("#fffaf0")
            draw_geometry(ax, core, CORE)
            for role, embedded, exposed in components.values():
                draw_geometry(ax, embedded, EMBEDDED)
                draw_geometry(ax, exposed, PRINCIPAL if role == "principal" else NANDI)
            ax.set_title(version, fontsize=12, loc="left", pad=8, color=EDGE, fontweight="bold")
            ax.text(.98, .96, f"{label}\n{z:.2f} m", transform=ax.transAxes, ha="right",
                    va="top", fontsize=9, color=EDGE)
            ax.set_xlim(limits[:2])
            ax.set_ylim(limits[2:])
            ax.set_aspect("equal")
            ax.xaxis.set_major_locator(MultipleLocator(2))
            ax.yaxis.set_major_locator(MultipleLocator(2))
            ax.tick_params(labelsize=8, colors=EDGE)
    fig.supxlabel("East (m)", y=.063, fontsize=10, color=EDGE)
    fig.supylabel("North (m)", x=.022, fontsize=10, color=EDGE)
    fig.legend(handles=[
        Patch(facecolor=CORE, edgecolor=EDGE, label="Retained core"),
        Patch(facecolor=EMBEDDED, edgecolor=EDGE, label="Shrine stone inside core"),
        Patch(facecolor=PRINCIPAL, edgecolor=EDGE, label="Exposed principal"),
        Patch(facecolor=NANDI, edgecolor=EDGE, label="Exposed nandī"),
    ], loc="lower center", bbox_to_anchor=(.52, .013), frameon=False, ncol=4, fontsize=9)
    fig.savefig(destination, dpi=155, facecolor=PAPER)
    plt.close(fig)
