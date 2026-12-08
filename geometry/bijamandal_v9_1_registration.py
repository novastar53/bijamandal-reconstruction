"""Preliminary image registration, not a survey. Run beside v9 plan JSON,
Stage 1 footprint CSV and the user's two satellite images image(3).webp and
image(8).webp. Python dependencies: numpy, scipy, matplotlib, pillow, shapely, opencv-python.
Only the outer lower-platform corners constrain the fit. The upper shrine
is a centred canonical hypothesis, not fitted to visible upper masonry.
"""
from pathlib import Path
import csv,json
import numpy as np
from scipy.optimize import least_squares
from PIL import Image
import cv2
import matplotlib.pyplot as plt
from shapely.geometry import shape,Polygon
from shapely.affinity import scale
D=Path(__file__).resolve().parent
im1=Image.open(D/'image(3).webp'); im=Image.open(D/'image(8).webp')
# Manual picks of four visible outer ledge ends in the larger screenshot.
picks=np.array([[724,390],[805,447],[840,525],[895,564]],float)
# Transfer picks to the calibrated screenshot by a robust feature-based similarity.
sift=cv2.SIFT_create(); ka,da=sift.detectAndCompute(np.array(im1.convert('L')),None); kb,db=sift.detectAndCompute(np.array(im.convert('L')),None)
pairs=cv2.BFMatcher().knnMatch(da,db,k=2); good=[a for a,b in pairs if a.distance<.73*b.distance]
M,mask=cv2.estimateAffinePartial2D(np.array([ka[a.queryIdx].pt for a in good]),np.array([kb[a.trainIdx].pt for a in good]),method=cv2.RANSAC,ransacReprojThreshold=3)
assert M is not None and mask.sum()>50
Q=picks@M[:,:2].T+M[:,2]
# 49.10 m line, endpoints manually read at pixel centres. This is a scale bar,
# not an assumption that the line coincides with the jagati's exact diameter.
pxm=np.linalg.norm(np.array([326.,445.])-np.array([320.,128.]))/49.10
old=np.loadtxt(D/'bijamandal_stage1_footprint.csv',delimiter=',',skiprows=1)
P=old[[1,3,5,7]]/old[:,0].max()
def transform(xy,params):
 cx,cy,a=params[:3]; rot=np.array([[np.cos(a),-np.sin(a)],[np.sin(a),np.cos(a)]])
 return np.asarray(xy)@rot.T*np.array([1,-1])*pxm+np.array([cx,cy])
def fit(free):
 def residual(p): return (transform(P*(p[3] if free else 25.5),p)-Q).ravel()
 return least_squares(residual,[285,280,0]+([25.5] if free else []),bounds=([0,0,-.15]+([15] if free else []),[676,530,.15]+([35] if free else []))).x
p=fit(False); pf=fit(True)
features={f['properties']['name']:shape(f['geometry']) for f in json.loads((D/'bijamandal_v9_plan.json').read_text())['features']}
print('features',features.keys())
base=Polygon(old*25.5/old[:,0].max()); shrine=features['canonical']; sanctum=features['sanctum']
# Distinct architectural levels; no assumed moulding offset from lower base to khura.
assert base.is_valid and shrine.is_valid and base.contains(shrine)
res=np.linalg.norm(transform(P*25.5,p)-Q,axis=1)/pxm
resfree=np.linalg.norm(transform(P*pf[3],pf)-Q,axis=1)/pxm
print('fixed fit',p,'rms',np.sqrt(np.mean(res**2)),'free',pf,'rms',np.sqrt(np.mean(resfree**2)))
print('min plan clearance',base.boundary.distance(shrine.boundary))
# Figure: raw + overlay, with full lower base inferred by symmetry and only four fit points observed.
fig,axs=plt.subplots(1,2,figsize=(14,8.1),facecolor='#f8f6f0');fig.subplots_adjust(left=.025,right=.975,top=.89,bottom=.16,wspace=.045)
for ax in axs:
 ax.imshow(im); ax.set_xlim(80,530);ax.set_ylim(505,60);ax.set_aspect('equal');ax.axis('off')
 ax.scatter(*Q.T,s=38,facecolor='#ffe395',edgecolor='#282b29',zorder=6)
 for i,(x,y) in enumerate(Q): ax.annotate(str(i+1),(x,y),xytext=(7,-8),textcoords='offset points',color='white',fontsize=10,weight='bold',bbox=dict(boxstyle='round,pad=.18',fc='#26332f',ec='none',alpha=.85))
axs[0].set_title('A · Surviving visible outer ledges',loc='left',fontsize=13,weight='bold')
axs[1].set_title('B · Registered hypotheses at two levels',loc='left',fontsize=13,weight='bold')
a=axs[1]
for poly,col,style,lw,label in [(base,'#8ee7ec','--',2,'51 m lower jagati (symmetry hypothesis)'),(shrine,'#ffd38b','-',2,'Canonical shrine at khura (hypothesis)'),(sanctum,'#fff4e5',':',1.5,'Sanctum (hypothesis)')]:
 xy=transform(poly.exterior.coords,p);a.plot(*xy.T,color=col,ls=style,lw=lw,label=label,zorder=4)
# Show fitted segment and residuals, not evidence of entire boundary.
xy=transform(old[:9]*25.5/old[:,0].max(),p);a.plot(*xy.T,color='#8ee7ec',lw=2.4,zorder=5,label='Fitted NE portion of lower base')
for q,r in zip(Q,transform(P*25.5,p)):a.plot([q[0],r[0]],[q[1],r[1]],color='#ff8880',lw=1.6,zorder=7)
a.plot(*p[:2],'+',color='white',ms=12,mew=1.8,zorder=7)
handles,labels=a.get_legend_handles_labels();fig.legend(handles,labels,loc='lower center',bbox_to_anchor=(.5,.055),fontsize=10,frameon=False,ncol=2,labelcolor='#29352e',labelspacing=.7)
axs[0].plot([100,100+10*pxm],[479,479],color='white',lw=3);axs[0].text(100+5*pxm,470,'10 m',color='white',ha='center',fontsize=10,weight='bold')
fig.suptitle('Bijamandal v9.1 | Preliminary satellite registration',fontsize=20,weight='bold',color='#26332f')
fig.text(.02,.015,'Manual ledge picks · screenshot scale from 49.10 m line · shrine not fitted to excavated wall traces · no survey control',fontsize=10,color='#48564e')
fig.savefig(D/'bijamandal_v9_1_site_overlay.png',dpi=200,bbox_inches='tight');plt.close(fig)
with (D/'bijamandal_v9_1_registration.json').open('w') as f: json.dump(dict(pixel_scale=pxm,source_to_calibrated=M.tolist(),manual_picks_original=picks.tolist(),transferred_picks=Q.tolist(),fixed_width_m=51,center_px=p[:2].tolist(),rotation_deg=float(np.degrees(p[2])),fixed_residuals_m=res.tolist(),fixed_rms_m=float(np.sqrt(np.mean(res**2))),free_width_m=float(pf[3]*2),free_rms_m=float(np.sqrt(np.mean(resfree**2))),free_center_px=pf[:2].tolist(),minimum_model_plan_clearance_m=base.boundary.distance(shrine.boundary),caveat='Fit to four apparent outer ledge ends, not upper masonry; no survey accuracy implied.'),f,indent=2)
