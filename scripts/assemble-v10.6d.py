"""Assemble v10.6d matched renders, cavity sections, and the legacy review."""
import argparse
import csv
import importlib.util
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
import numpy as np
from PIL import Image, ImageDraw
import trimesh as tm

SOURCE = Path(__file__).resolve().parent / "assemble-v10.6c.py"
spec = importlib.util.spec_from_file_location("plates", SOURCE)
plates = importlib.util.module_from_spec(spec)
spec.loader.exec_module(plates)
PAPER, INK, EDGE = plates.PAPER, plates.INK, plates.EDGE
ROLES = [("karna","Karṇa","S1-4-1"),("pratiratha","Pratiratha","S1-3-1")]
PALETTE = {"standard":"#94633b","deeper":"#366e72"}


def depth_profiles(data, checks, path):
    fig, axes = plt.subplots(2,3,figsize=(12.,8.1),constrained_layout=True,facecolor=PAPER)
    fig.suptitle("Aperture taper and usable sculptural volume",fontsize=20,color=INK)
    for r,(_,label,bay) in enumerate(ROLES):
        for mode in PALETTE:
            rows = data[bay][mode]
            z = [float(row["height_above_bay_base_m"]) for row in rows]
            colour = PALETTE[mode]
            mouth = [float(row["mouth_width_m"]) for row in rows]
            narrow = [float(row["min_width_through_depth_m"]) for row in rows]
            axes[r,0].fill_betweenx(z,narrow,mouth,color=colour,alpha=.12)
            axes[r,0].plot(mouth,z,color=colour)
            lo = [float(row["min_depth_middle_60pct_m"]) for row in rows]
            hi = [float(row["max_depth_middle_60pct_m"]) for row in rows]
            axes[r,1].fill_betweenx(z,lo,hi,color=colour,alpha=.16)
            axes[r,1].plot(hi,z,color=colour)
            air = [float(row["row_air_area_m2"]) for row in rows]
            record = checks["bays"][bay]["trials"][mode]
            axes[r,2].plot(air,z,color=colour,label=f'{mode}  {record["axis_connected_void_m3"]:.3f} m³')
        for ax,desc in zip(axes[r],("Mouth width (m)","Depth at the middle 60% (m)","Air cross-section (m²)"),strict=True):
            ax.set(facecolor=PAPER,xlabel=desc,ylabel="Above pilaster base (m)",title=label)
            ax.grid(alpha=.18)
        axes[r,2].legend(frameon=False,loc="upper left",fontsize=8)
    fig.legend(handles=[Line2D([0],[0],color=colour,label=mode.capitalize()) for mode,colour in PALETTE.items()],
               loc="outside lower center",ncols=2,frameon=False)
    fig.savefig(path,dpi=132,facecolor=PAPER)
    plt.close(fig)


def sections(study,views,path):
    fig,axes = plt.subplots(2,2,figsize=(10.3,8.4),constrained_layout=True,facecolor=PAPER)
    fig.suptitle("Niche sections from the exported geometry",fontsize=20,color=INK)
    for row,(role,label,_) in enumerate(ROLES):
        data = views[role]
        centre = np.array(data["centre"])
        normal = np.array(data["normal"])
        across = np.array(data["across"])
        up = np.array([0,1.,0])
        for mode,color in PALETTE.items():
            scene = tm.load(study/f"{role}-{mode}.glb",force="scene")
            meshes = {node:scene.geometry[key].copy().apply_transform(pose)
                      for node in scene.graph.nodes_geometry for pose,key in [scene.graph[node]]}
            for column,(plane,origin,x,y) in enumerate([
                    (up,centre-(.50-.28)*9.10316*up,across,normal),
                    (across,centre,normal,up)]):
                ax = axes[row,column]
                for name,mesh in meshes.items():
                    cut = tm.intersections.mesh_plane(mesh,plane,origin)
                    if len(cut):
                        delta = cut-origin
                        style = "--" if mode=="standard" else "-"
                        ax.add_collection(LineCollection(np.stack((delta@x,delta@y),axis=-1),colors=color,
                                                         linewidths=1.30,linestyles=style,alpha=.85))
                prefix = "horizontal aperture" if column==0 else "vertical through centre"
                ax.set(title=f"{label} · {prefix}",facecolor=PAPER)
                ax.axhline(0,color=EDGE,lw=.6)
                ax.axvline(0,color=EDGE,lw=.6)
                if column==0:
                    ax.set(xlim=(-.54,.54),ylim=(-.14,.17),
                           xlabel="Across face (m)",ylabel="Outward (m)")
                else:
                    ax.set(xlim=(-.16,.18),ylim=(-3.85,.62),
                           xlabel="Outward (m)",ylabel="Above bay centre (m)")
                ax.text(.02,.96,"Depth scale exaggerated",transform=ax.transAxes,va="top",fontsize=7,color=INK)
    fig.legend(handles=[Line2D([0],[0],color=color,label=mode.capitalize(),
                                linestyle="--" if mode=="standard" else "-") for mode,color in PALETTE.items()],
               loc="outside lower center",ncols=2,frameon=False)
    fig.savefig(path,dpi=135,facecolor=PAPER)
    plt.close(fig)


def legacy_plate(archive,path):
    scene=tm.load(archive,force="scene")
    labels = [
        ("02","Shaft"),("03","Pedestal"),("04","Capital"),("05","Colonnettes"),
        ("06","Miniature pavilions"),("07","Pointed arch"),("08","Inner fillet"),("12","Upper panel"),
        ("14","Mask"),("16","Chain"),("17","Bell"),("20","Bead line"),
    ]
    output=Image.new("RGB",(1190,908),PAPER)
    draw=ImageDraw.Draw(output)
    draw.text((32,19),"Review of inherited bay components",font=plates.font(35,True),fill=INK)
    draw.text((32,70),"v10.5d archive · original meshes shown separately · each view fitted to its own bounds",
              font=plates.font(17),fill=INK)
    for i,(number,label) in enumerate(labels):
        node=next(key for key in scene.graph.nodes_geometry if key.startswith(f"old_wall_S1-4-1_{number}_"))
        _, mesh_key = scene.graph[node]
        mesh=scene.geometry[mesh_key]
        v=mesh.vertices[:,[0,1,2]]
        projected=np.column_stack([v[:,0]+.34*v[:,2],v[:,1]+.17*v[:,2]])
        lo,hi=np.min(projected,axis=0),np.max(projected,axis=0)
        cx,cy = 32+(i%4)*287, 120+(i//4)*252
        scale=min(232/max(hi[0]-lo[0],.01),187/max(hi[1]-lo[1],.01))
        uv=(projected-(hi+lo)/2)*scale
        xy=np.column_stack([uv[:,0]+cx+133,-uv[:,1]+cy+125])
        draw.rectangle((cx,cy+24,cx+267,cy+226),outline=EDGE,fill="#ede3d4")
        depth=v[:,2]-.34*v[:,0]-.17*v[:,1]
        face_depth=depth[mesh.faces].mean(axis=1)
        normals=mesh.face_normals
        shades=(.55+.45*np.maximum(0,normals@np.array([-.23,.52,.82])))*np.array([190,154,119])[:,None]
        for f in np.argsort(face_depth):
            draw.polygon([tuple(point) for point in xy[mesh.faces[f]]], fill=tuple(shades[:,f].astype(int)))
        draw.text((cx,cy),label,font=plates.font(19,True),fill=INK)
    output.save(path,quality=92,method=5)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study",type=Path)
    parser.add_argument("verification",type=Path)
    parser.add_argument("figures",type=Path)
    parser.add_argument("--archive",type=Path,required=True)
    args=parser.parse_args()
    captures=args.study/"captures"
    args.figures.mkdir(parents=True,exist_ok=True)
    def print_plate(title,subtitle,cells,filename,size):
        plates.plate(title,subtitle,cells,captures,args.figures/filename,size=size)
    full_slim=(265,0,635,720)
    cells=[
        [(f"{label} · {version}",f"{role}-{suffix}-{view}-clay-diffuse",full_slim)
         for role,label,_ in ROLES for version,suffix in [("v10.6c","v106c"),("v10.6d","deeper")]]
        for view in ("front","oblique")]
    print_plate("Complete pilasters and niches","Matched elevations above and matched obliques below · architectural clay",
                cells,"v10.6d-isolated.webp",(270,525))
    cells=[
        [(f"{label} · {version}",f"quadrant-{version}-quadrant-{view}-clay-diffuse",None)
         for label,version in [("Two study bays","v106c"),("Ten study bays","v106d")]]
        for view in ("east","north","oblique")]
    print_plate("East–north jaṅghā quadrant","East elevation, north elevation and oblique · matched to v10.6c",
                cells,"v10.6d-quadrant.webp",(625,500))
    scenarios=[("Clay · diffuse","clay","diffuse"),("Clay · oblique","clay","oblique"),
               ("Weathered sandstone · diffuse","weathered","diffuse"),
               ("Weathered sandstone · oblique","weathered","oblique")]
    cells=[[(label,f"quadrant-v106d-quadrant-oblique-{material}-{light}",None)
            for label,material,light in scenarios]]
    print_plate("Integrated quadrant · stone and daylight","Matched orthographic view with the released sandstone textures",
                cells,"v10.6d-materials.webp",(460,368))
    cells=[[(f"{label} · {mode} · {material}",f"{role}-{mode}-recess-oblique-{material}-oblique",(214,0,686,720))
            for mode in ("standard","deeper") for material in ("clay","weathered")] for role,label,_ in ROLES]
    print_plate("Standard and deeper unfigured niches","Matched recess close-ups · clay and weathered sandstone under oblique light",
                cells,"v10.6d-recesses.webp",(290,441))
    check=json.loads((args.verification/"checks.json").read_text())
    data={bay:{mode:[] for mode in PALETTE} for _,_,bay in ROLES}
    with (args.verification/"aperture-sections.csv").open() as source:
        for row in csv.DictReader(source):
            if row["bay"] in data:
                data[row["bay"]][row["trial"]].append(row)
    depth_profiles(data,check,args.figures/"v10.6d-aperture-profiles.png")
    sections(args.study,json.loads((args.study/"views.json").read_text()),args.figures/"v10.6d-sections.png")
    legacy_plate(args.archive,args.figures/"v10.6d-legacy-components.webp")


if __name__=="__main__":
    main()
