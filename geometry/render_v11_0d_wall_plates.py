"""Generate the annotated masonry layout, measured sections and matched renders."""
import argparse
import json
from collections import Counter
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection, PatchCollection
from matplotlib.patches import Polygon as DrawPolygon, Rectangle
import numpy as np
from shapely.geometry import box
import trimesh as tm

from render_v11_0c_review_plates import GRADES, INK, PAPER, masks, plate
from study_v11_0a_masonry import Slice, mesh_sha, placed_mesh, stone_cut
from study_v11_0b_masonry import polygons
from study_v11_0d_jangha_masonry import WALL

BED='#89523a'
HEAD='#1c6a65'
NICHE='#8c8b4a'
MARGIN='#826e5e'
RULE='#d9c9ba'


def read(path):
    return json.loads(path.read_text())


def save(fig,path):
    fig.savefig(path,dpi=150,facecolor=PAPER,pil_kwargs={'quality':91,'method':6})
    plt.close(fig)


def base_axis(ax):
    ax.set_facecolor(PAPER)
    for spine in ax.spines.values():
        spine.set_color(RULE)
    ax.tick_params(colors=INK,labelsize=9)
    ax.xaxis.label.set_color(INK)
    ax.yaxis.label.set_color(INK)


def extent(data):
    return np.array(data['native_bounds_m'])


def drawing(root,source,layout):
    assert mesh_sha(source)==layout['source_model_sha256']
    approved=tm.load(source,force='scene',process=False)
    solid,_=stone_cut(Slice(placed_mesh(approved,WALL)),11.575)
    quadrant=solid.intersection(box(0,-20,20,0))
    joints=layout['joints']
    items=layout['stone_units']
    fig=plt.figure(figsize=(12,7.8),facecolor=PAPER)
    fig.text(.065,.94,'Southeast jaṅghā masonry',fontsize=24,color=INK,weight='bold')
    fig.text(.065,.895,'H1  /  South passage at left, east passage at top of plan',fontsize=12,color=INK)
    plan=fig.add_axes([.075,.11,.44,.73])
    base_axis(plan)
    plan.set(xlim=(-1,20),ylim=(-20,1),aspect='equal',xlabel='East (m)',ylabel='North (m)')
    plan.set_xticks(range(0,21,5)); plan.set_yticks(range(-20,1,5))
    for patch in polygons(quadrant):
        plan.add_patch(DrawPolygon(np.asarray(patch.exterior.coords),facecolor='#e3d4be',edgecolor=MARGIN))
        for hole in patch.interiors:
            plan.add_patch(DrawPolygon(np.asarray(hole.coords),facecolor=PAPER,edgecolor=MARGIN))
    plan.axvspan(0,2.85,alpha=.11,color=NICHE)
    plan.axhspan(-2.85,0,alpha=.11,color=NICHE)
    plan.text(.30,-18.6,'S',fontsize=10,color=INK,weight='bold')
    plan.text(18.7,-1.25,'E',fontsize=10,color=INK,weight='bold')
    for row in items:
        b=extent(row)
        if row['role']!='Pilaster assembly' or not row['node'].endswith('--upper-facing'):
            continue
        mid=b.mean(axis=0)[:2]
        away=mid/np.linalg.norm(mid)
        plan.annotate(row['assembly_id'].replace('S4-',''),xy=mid,xytext=mid+1.65*away,
            fontsize=8,color=INK,ha='center',va='center',arrowprops={'arrowstyle':'-','color':MARGIN,'lw':.5})
    beds=[(j['surface_start_xy_m'],j['surface_end_xy_m']) for j in joints if j['type']=='bed']
    plan.add_collection(LineCollection(beds,colors=BED,linewidths=1.3,alpha=.82))
    head=np.array([np.mean([j['surface_start_xy_m'],j['surface_end_xy_m']],axis=0)
                   for j in joints if j['type']=='head'])
    plan.scatter(*head.T,s=12,c=HEAD,zorder=7)
    plan.text(6.5,-2.45,'S4-2 to S4-6 face IDs',color=INK,fontsize=9)
    plan.text(6.5,-3.45,'Shaded strips protect the approaches',color=INK,fontsize=8)

    elevation=fig.add_axes([.57,.19,.35,.61])
    base_axis(elevation)
    elevation.set(title='Developed register diagram',ylim=(10.2,20.22),xlim=(0,90),
                  ylabel='Elevation above base (m)',xlabel='South to east (angular projection)')
    elevation.set_xticks([0,22.5,45,67.5,90]); elevation.set_xticklabels(['S','22.5°','45°','67.5°','E'])
    def angle(xy):
        return np.degrees(np.arctan2(xy[0],-xy[1]))
    fields={}
    for row in items:
        if row['role']=='Niche frame and backing' and row['node'].endswith('--recess-back'):
            b=extent(row)
            mid=float(angle(b.mean(axis=0)))
            fields[row['assembly_id']]=(mid,b)
    for bay,(mid,b) in sorted(fields.items()):
        elevation.add_patch(Rectangle((mid-1.35,b[0,2]),2.7,b[1,2]-b[0,2],
                                       color=NICHE,alpha=.26,linewidth=0))
    for j in joints:
        a,b=map(angle,[j['surface_start_xy_m'],j['surface_end_xy_m']])
        if j['type']=='bed':
            elevation.plot([a,b],[(j['z0']+j['z1'])/2]*2,color=BED,lw=1.5,solid_capstyle='butt')
        else:
            mid=(a+b)/2
            elevation.plot([mid,mid],[j['z0'],j['z1']],color=HEAD,lw=1.2)
    for z in (10.342631,20.026842):
        elevation.axhline(z,color=MARGIN,lw=.7,ls=':')
    fig.text(.58,.122,'Bed segments',color=BED,fontsize=10)
    fig.text(.70,.122,'Head joints',color=HEAD,fontsize=10)
    fig.text(.81,.122,'Niche backing',color=NICHE,fontsize=10)
    fig.text(.58,.080,'Joint visibility is exaggerated in the drawing.',color=INK,fontsize=9)
    fig.text(.58,.052,'A broken bed indicates a protected field or a deliberate stop.',color=INK,fontsize=8)
    save(fig,root/'v11.0d-wall-layout.webp')


def profiles(root,layout,audit):
    by_key={j['joint']:j for j in audit['joint_checks']}
    head=next(j for j in layout['joints'] if j['type']=='head' and 'jamb' in j['role'])
    reference=by_key[head['key']]
    near=next(j for j in layout['joints'] if j['role']=='pedestal-bed' and j['join_start']
              and j['edge_role']=='short ratha return')
    bed=by_key[near['key']]
    fig,axes=plt.subplots(1,3,figsize=(12,4.2),facecolor=PAPER)
    fig.subplots_adjust(top=.67,bottom=.21,left=.075,right=.97,wspace=.37)
    fig.text(.072,.88,'Measured V-joint sections',fontsize=22,color=INK,weight='bold')
    fig.text(.072,.785,'Samples from the reopened study mesh. Dimensions in millimetres.',fontsize=11,color=INK)
    for ax in axes:
        base_axis(ax)
        ax.grid(color=RULE,linewidth=.4)
    ask={'start':'commencement','fade-in':'19 mm into fade','mid plateau':'full profile'}
    for key,label in ask.items():
        row=next(r for r in reference['sections'] if r['station']==key)
        axes[0].plot(1000*np.array(row['sample_offsets_m']),1000*np.array(row['measured_recess_m']),
                     marker='.',color={'start':MARGIN,'fade-in':BED,'mid plateau':HEAD}[key],label=label)
    axes[0].set(title=f"{head['key']} · width section",xlabel='Across joint (mm)',ylabel='Recess (mm)')
    axes[0].legend(loc='upper left',fontsize=7,frameon=False)
    samples=reference['sections']
    along=np.array([r['coordinates_native_m'][3][2]-head['z0'] for r in samples])*1000
    depth=np.array([r['measured_peak_m'] for r in samples])*1000
    axes[1].plot(along,depth,color=HEAD,marker='.')
    axes[1].axvspan(0,38,color=BED,alpha=.16)
    axes[1].axvspan(along[-1]-38,along[-1],color=BED,alpha=.16)
    axes[1].set(title=f"{head['key']} · along head",xlabel='Above commencement (mm)',ylabel='Recess (mm)')
    target=next(r for r in bed['sections'] if r['station']=='mid plateau')
    axes[2].plot(1000*np.array(target['sample_offsets_m']),1000*np.array(target['measured_recess_m']),
                 marker='.',color=BED)
    axes[2].set(title=f"{near['key']} · return bed",xlabel='Height from bed centre (mm)',ylabel='Recess (mm)')
    for ax in axes:
        ax.set_ylim(-.15,4.6)
    fig.text(.075,.055,'The 38 mm head fades and 6 × 4 mm full V are proposed model dimensions.',color=INK,fontsize=9)
    save(fig,root/'v11.0d-wall-profiles.webp')


def comparisons(root):
    captures=root/'captures'
    before_after=('retained','jointed')
    def pair(view,material,lighting):
        return [captures/f'{view}-{material}-{lighting}-{variant}.png' for variant in before_after]
    disclaimer='H1 · accepted v11.0c at left · southeast jaṅghā trial at right · identical cameras'
    plate(root/'v11.0d-wall-southeast.webp','Southeast wall in context',disclaimer,
          [(label,pair('southeast',key,'diffuse')) for key,label in GRADES.items()],
          width=630,height=410)
    plate(root/'v11.0d-wall-daylight.webp','Ground approach · daylight comparison',disclaimer,
          [(f'{GRADES[grade]} · {daylight}',pair('ground',grade,mode))
           for grade in ('fresh','weathered') for mode,daylight in [('diffuse','diffuse'),('rake','raking')]],
          width=630,height=410)
    plate(root/'v11.0d-wall-isolated.webp','Isolated architectural assemblies',disclaimer,
          [(name,pair(view,'weathered','diffuse')) for view,name in [
              ('pilaster','S4-2-1 pilaster'),('niche','S4-4-2 niche and pediment'),('ratha','S4-4 ratha return')]],
          width=630,height=410)
    plate(root/'v11.0d-wall-interfaces.webp','Wall and receiving architecture',disclaimer,
          [('Original clay lighting at the lower approaches',pair('ground','clay','diffuse')),
           ('Upper receiving courses and cornice · diffuse',pair('receiving','weathered','diffuse')),
           ('Upper receiving courses and cornice · raking',pair('receiving','weathered','rake'))],
          width=630,height=410)
    browser=read(root/'wall-browser.json')
    silhouettes=[]
    for row in browser['rows']:
        if row['variant']!='retained' or row['view'] in ('pilaster','ratha','niche'):
            continue
        a,b=(masks(path) for path in pair(row['view'],row['material'],row['lighting']))
        silhouettes.append({'view':row['view'],'material':row['material'],'lighting':row['lighting'],
                            'changed_mask_pixels':int((a^b).sum()),'union_pixels':int((a|b).sum())})
    timings=[]
    for material in ('clay','weathered'):
        for variant in before_after:
            trials=[row for row in browser['timings'] if row['material']==material and row['variant']==variant]
            frames=np.asarray([v for row in trials for v in row['performance']['gpuMs']])
            middle,p95,p99=np.quantile(frames,[.5,.95,.99])
            assert len(frames)==72
            assert len({row['calls'] for row in trials})==1
            r=trials[0]
            timings.append({'material':material,'variant':variant,'sample_count':len(frames),
                'gpu_median_ms':middle,'gpu_p95_ms':p95,'gpu_p99_ms':p99,
                'tracked_geometry_buffers_bytes':r['bufferBytes'],'draw_calls':r['calls'],
                'submitted_triangles':r['triangles'],'world_bounds_m':r['bounds']})
    return {'chrome':browser['browser'],'adapter':browser['rows'][0]['adapter'],'viewport':browser['viewport'],
            'render_pairs':len(browser['rows'])//2,'original_clay_lighting':True,
            'screen_mask_comparisons':silhouettes,'direct_gpu_timings':timings}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('study',type=Path)
    parser.add_argument('approved_full_h1',type=Path)
    args=parser.parse_args()
    root=args.study
    layout=read(root/'southeast-wall-layout.json')
    audit=read(root/'southeast-wall-sections.json')
    drawing(root,args.approved_full_h1,layout)
    profiles(root,layout,audit)
    browser=comparisons(root)
    measured=[row for j in audit['joint_checks'] for row in j['sections']]
    v=[row for row in measured if abs(row['target_width_m']-.006)<1e-8]
    packed={key:val for key,val in audit.items() if key!='joint_checks'}
    packed['comparisons']={**packed['comparisons'],
        'joined_corner_count':len(packed['comparisons']['joined_corner_samples']),
        'max_joined_corner_error_m':max(r['miter_boundary_error_m'] for r in packed['comparisons']['joined_corner_samples']),
        'max_mitre_bisector_recess_m':max(r['mitre_bisector_recess_m'] for r in packed['comparisons']['joined_corner_samples'])}
    packed['comparisons'].pop('joined_corner_samples')
    result={'joint_schedule':{'bed_runs':sum(r['type']=='bed' for r in layout['joints']),
              'head_joints':sum(r['type']=='head' for r in layout['joints']),
              'architectural_components':Counter(r['role'] for r in layout['stone_units']),
              'plain_facing_zones':len(layout['plain_facing_zones'])},
            'sampled_min_full_width_mm':1000*min(row['measured_width_m'] for row in v),
            'sampled_max_full_width_mm':1000*max(row['measured_width_m'] for row in v),
            'sampled_min_full_depth_mm':1000*min(row['measured_peak_m'] for row in v),
            'sampled_max_full_depth_mm':1000*max(row['measured_peak_m'] for row in v),
            'minimum_sampled_remaining_stone_mm':1000*min(row['proof_of_stone_behind_recess_m'] for row in measured),
            'seven_point_width_sections':len(measured),'geometric_audit':packed,'browser':browser}
    (root/'southeast-wall-review-summary.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    main()
