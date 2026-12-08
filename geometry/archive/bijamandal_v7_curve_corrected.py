"""Comparative smooth-envelope fit from Hardy fig. 2.74, close-up photo supplied by user.
Coordinates are in a 1056x1407 resized image cropped to (290,220,740,810).
Manual approximate points on outermost continuous flank, excluding ornamental projections.
No photogrammetric rectification. Model is a comparative hypothesis, not a site survey.
"""
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt
from PIL import Image
D=Path(__file__).resolve().parent
im=Image.open(D/'image(6).webp').resize((1056,1407)).crop((290,220,740,810))
# y, left and right edge, approximate visually selected points
pts=np.array([[20,125,330],[60,111,341],[100,99,353],[140,90,362],[180,79,372],[220,70,382],[260,63,390],[300,55,397],[340,50,402],[380,44,407],[420,41,410],[460,41,410],[500,40,410]],float)
y,l,r=pts.T
# Fit the width of the main continuous flank, constrained to vertical tangent at its foot.
y_top=16.; y_foot=520.; y_cornice=575.
t=(y_foot-y)/(y_foot-y_top)
A=np.column_stack([np.ones_like(t),-t*t]); W0,K=np.linalg.lstsq(A,r-l,rcond=None)[0]
center=np.mean((r+l)/2)
width=lambda y: W0-K*np.maximum(0,(y_foot-y)/(y_foot-y_top))**2
rms=np.sqrt(np.mean((width(y)-(r-l))**2))
Y=np.linspace(y_cornice,y_top,400); W=width(Y)
# Full shrine width reference at the cornice is estimated separately, not taken from flank.
ref_cornice=430.; Z0=5.14+16*23/19; Z1=83.34-9.8
T=(y_cornice-Y)/(y_cornice-y_top); Z=Z0+(Z1-Z0)*T
np.savetxt(D/'bijamandal_v7_smooth_profile.csv',np.column_stack([T,Z,W/W0,34*W/W0,34*W/ref_cornice]),delimiter=',',header='normalized_tower_height,model_z_m,relative_main_flank_width,width_m_if_34m_flank_base,width_m_if_34m_cornice',comments='')
fig,ax=plt.subplots(1,2,figsize=(11,8.2),layout='constrained',gridspec_kw={'width_ratios':[1.12,1]})
ax[0].imshow(im); solid=Y<=y_foot
for side in [-1,1]:
 ax[0].plot(center+side*W[solid]/2,Y[solid],color='#c03528',lw=2.2)
 ax[0].plot(center+side*W[~solid]/2,Y[~solid],color='#c03528',lw=1.5,ls='--')
ax[0].scatter(np.r_[l,r],np.r_[y,y],s=11,facecolors='none',edgecolors='#196a9a',linewidths=.9)
ax[0].axis('off');ax[0].set_title('A. Smooth flank fitted to Hardy’s elevation',fontsize=11,pad=10)
ax[0].text(.01,-.035,'Red: fitted envelope  •  Blue: approximate sampled points\nDashed: extension to cornice (conjectural)',transform=ax[0].transAxes,fontsize=9,va='top')
old=np.genfromtxt(D/'bijamandal_v7_silhouette.csv',delimiter=',',names=True)
ax[1].plot(old['relative_width'],old['normalized_tower_height'],':o',color='#858585',lw=1.5,ms=3,label='Previous trace (mixed features)')
ax[1].plot(W[solid]/W0,T[solid],color='#c03528',lw=2.5,label='Corrected continuous envelope')
ax[1].plot(W[~solid]/W0,T[~solid],'--',color='#c03528',lw=1.5,label='Conjectural lower extension')
ax[1].set(xlabel='Width / main-flank base width',ylabel='Normalised height above cornice',ylim=(0,1),xlim=(.43,1.04),title='B. Corrected taper profile');ax[1].grid(alpha=.18);ax[1].legend(loc='lower left',fontsize=8)
fig.suptitle('BIJAMANDAL V7  |  Smooth śikhara envelope',fontsize=15,weight='bold');fig.savefig(D/'bijamandal_v7_smooth_trace.png',dpi=180,bbox_inches='tight')
print(f'base width {W0:.3f}px; K {K:.3f}px; taper coefficient {K/W0:.5f}; shoulder ratio {1-K/W0:.5f}; width RMS {rms:.3f}px; t0 {(y_cornice-y_foot)/(y_cornice-y_top):.5f}; center {center:.2f}px; 34m flank top {34*(1-K/W0):.2f}; 34m cornice flank base {34*W0/ref_cornice:.2f}, top {34*(W0-K)/ref_cornice:.2f}')
