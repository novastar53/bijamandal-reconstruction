"""Manual digitization of the right elevation in Hardy (2015), p.73 fig.2.74.
Coordinates refer to the cropped user photograph; no lens/perspective correction.
This is a comparative design template, not measured Bijamandal archaeology.
"""
from pathlib import Path
import numpy as np
import csv
from PIL import Image
import matplotlib.pyplot as plt
D=Path(__file__).resolve().parent
im=Image.open(D/'image(7).webp')
# crop used for manual digitization
im=im.crop((int(700*1537/1056),int(195*2048/1407),int(1010*1537/1056),int(805*2048/1407)))
# y from top of photograph, manually picked silhouette of main tower (not side finials)
profile=np.array([[635,31,419],[590,48,397],[540,50,390],[460,58,383],[383,73,367],[310,85,353],[245,99,340],[194,111,324],[143,117,318],[110,124,312]],float)
# Representative roof rows: lower edge and upper edge, central outer, middle and inner chain centres on left side.
rows=np.array([[635,587,111,150,174],[543,501,117,153,174],[461,425,126,156,177],[383,346,134,161,180],[310,277,142,165,183],[246,219,155,174,187],[194,165,162,179,190]],float)
START=5.14+16*23/19; SHOULDER=83.34-9.8; H=SHOULDER-START
z=lambda y: START+(635-y)/525*H
with open(D/'bijamandal_v7_silhouette.csv','w',newline='') as f:
 w=csv.writer(f);w.writerow(['source_y_px','source_left_px','source_right_px','normalized_tower_height','relative_width','model_z_m','model_width_m_if_lower_34m'])
 for y,l,r in profile:w.writerow([y,l,r,(635-y)/525,(r-l)/388,z(y),34*(r-l)/388])
with open(D/'bijamandal_v7_tier_trace.csv','w',newline='') as f:
 w=csv.writer(f);w.writerow(['row','roof_base_y_px','roof_top_y_px','outer_chain_center_x_px','middle_chain_center_x_px','inner_chain_center_x_px','roof_base_model_z_m','roof_top_model_z_m','roof_height_m'])
 for i,(b,t,a,c,d) in enumerate(rows,1):w.writerow([i,b,t,a,c,d,z(b),z(t),z(t)-z(b)])
fig,ax=plt.subplots(1,2,figsize=(10,9),layout='constrained')
ax[0].imshow(im);ax[0].plot(profile[:,1],profile[:,0],'-o',c='#cf412c',lw=1.7,ms=3);ax[0].plot(profile[:,2],profile[:,0],'-o',c='#cf412c',lw=1.7,ms=3)
for i,(b,t,*xx) in enumerate(rows,1):
 ax[0].plot([95,340],[b,b],c='#156a8a',lw=.8,alpha=.85);ax[0].plot(xx,[(b+t)/2]*3,'o',ms=4,c='#156a8a');ax[0].text(8,(b+t)/2,str(i),color='#156a8a',fontsize=9,weight='bold')
ax[0].set_title('A | Manually traced reference\nHardy, fig. 2.74, right-hand elevation',fontsize=11);ax[0].axis('off')
t=(635-profile[:,0])/525; r=(profile[:,2]-profile[:,1])/388
ax[1].plot(r,t,'o-',label='Hardy tracing',color='#a7432c',lw=2);tt=np.linspace(0,1,100);ax[1].plot(1-.4*tt**1.85,tt,'--',label='v6 procedural taper parameter',color='#156a8a');ax[1].set(xlim=(.35,1.04),ylim=(0,1),xlabel='Width / lower tower width',ylabel='Normalized height above cornice',title='B | Relative silhouette comparison');ax[1].grid(alpha=.2);ax[1].legend(loc='lower left',fontsize=9)
fig.suptitle('BIJAMANDAL V7 STUDY / comparative tower tracing',fontsize=14,weight='bold')
fig.savefig(D/'bijamandal_v7_hardy_trace.png',dpi=180)
print('start',START,'height',H,'roof heights',np.round(z(rows[:,1])-z(rows[:,0]),2),'shoulder ratio',r[-1])
