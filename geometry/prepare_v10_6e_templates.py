"""Fit approved v10.6d detail templates to the archived v10.5d mounting faces."""

import argparse
from hashlib import file_digest
from pathlib import Path

import numpy as np
import trimesh as tm

from bijamandal_v10_4c_integration import ACCEPTED_REPEATS
from study_v10_4_gavaksha import save_json
from study_v10_5_mahanasi import GENERATED
from study_v10_6a_jangha import BAY, HEIGHTS, compare_wall_archive, wall_node
from study_v10_6c_pilasters import QUADRANT_WIDTHS, shaft_face
from study_v10_6d_niches import DEPTH_CONFIGS, assembly, bounds_for, orient


def prepare(destination, archives, previous):
    destination.mkdir(parents=True,exist_ok=True)
    for path in previous.glob("archived-v106c-*.glb"):
        target=destination/path.name
        target.write_bytes(path.read_bytes())
    records, sources = {}, {}
    for i,height in enumerate(HEIGHTS,1):
        file=archives/f"bijamandal_v10_5d-h{i}.glb"
        model=tm.load(file,force="scene")
        assert abs(model.extents[1]-height)<.005
        names={name for name in model.graph.nodes_geometry if wall_node(name)}
        if i==1:
            base=model
            base_names=names
        else:
            compare_wall_archive(base,model,base_names)
        with file.open("rb") as stream:
            sources[f"h{i}"]=file_digest(stream,"sha256").hexdigest()
    bays=sorted({match[1] for name in base_names if (match:=BAY.fullmatch(name))})
    assert bays==[f"S{q}-{row}-{side}" for q in range(1,5) for row in range(2,7) for side in (1,2)]
    sets={}
    output=tm.Scene()
    replaced=[]
    for bay in bays:
        role="karna" if bay.split("-")[1]=="4" else "pratiratha"
        shaft_name=f"old_wall_{bay}_02_pilaster_shaft"
        matrix,key=base.graph[shaft_name]
        shaft=base.geometry[key]
        world,lengths,axes=orient(matrix)
        # Mirrors share a template only when their developed scale agrees.
        signature=(role,*np.round(lengths,8).tolist())
        if signature not in sets:
            family=f"{role}-{len(sets)+1}"
            parts,lip,back,width,height=assembly(shaft,role,"deeper",lengths)
            sets[signature]=(family,parts)
            for name,mesh in parts.items():
                if name!="shaft":
                    node=f"{family}--{name}"
                    output.add_geometry(mesh,geom_name=node,node_name=node)
        family,parts=sets[signature]
        archived={name:base.geometry[base.graph[name][1]] for name in names if name.startswith(f"old_wall_{bay}_")}
        assert len(archived)==12
        old,new=bounds_for(archived),bounds_for(parts)
        assert (new[0]>=old[0]-1e-6).all() and (new[1]<=old[1]+1e-6).all()
        removed=sorted(archived.keys()-{shaft_name})
        replaced.extend(removed)
        centre,span,front=shaft_face(shaft)
        assert abs(centre)<1e-7 and axes[:,2]@world[:3,3]>0
        records[bay]={"shaft":shaft_name,"template":family,"family":role,"old_trim_nodes":removed,
                      "developed_usable_width_m":span*lengths[0],"waist_fraction":QUADRANT_WIDTHS[role],
                      "waist_width_m":span*lengths[0]*QUADRANT_WIDTHS[role]}
    assert len(sets)==3 and len(replaced)==440
    output.export(destination/"approved-template-parts.glb")
    assert len(output.graph.nodes_geometry)==39
    save_json(destination/"plan.json", {"source_full_sha256":sources,"faces":records,
              "removed":sorted(replaced),"heights_m":dict(zip(sources,HEIGHTS,strict=True)),
              "depth_config":DEPTH_CONFIGS["deeper"],"jala_repeats_per_face":ACCEPTED_REPEATS})
    print("Prepared 39 components across three developed-width templates and forty inherited mounts.")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives",type=Path,default=GENERATED/"v10.5d-study")
    parser.add_argument("--previous",type=Path,default=GENERATED/"v10.6d-study")
    parser.add_argument("--output",type=Path,default=GENERATED/"v10.6e-study")
    args=parser.parse_args()
    prepare(args.output,args.archives,args.previous)
