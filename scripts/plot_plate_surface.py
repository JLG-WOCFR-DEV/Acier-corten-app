"""Render the fixed PRO79 diagnostic contract (requires numpy and matplotlib)."""
import argparse
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from matplotlib.colors import Normalize
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--surface',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
args=parser.parse_args()
p=json.loads(args.surface.read_text())
if p['kind']!='ExperimentalSolidSurface' or p['schema_version']!=1:
    raise ValueError('Contrat de surface incompatible')
xyz=np.array(p['surface']['positions_mm']);tri=np.array(p['surface']['triangles'])
fig=plt.figure(figsize=(12,6.2),facecolor='#faf9f5')
for idx,(state,scale,title) in enumerate(zip(p['states'],(20,200),('Sous pression 4 MPa','Après décharge complète'))):
    ax=fig.add_axes([.025+.49*idx,.28,.44,.50],projection='3d',facecolor='#faf9f5')
    u=np.array(state['displacements_mm']); deformed=xyz+scale*u
    values=u[:,2]*1000;norm=Normalize(vmin=float(values.min()),vmax=0)
    colors=plt.colormaps['viridis'](norm(values[tri].mean(axis=1)))
    surface=Poly3DCollection(deformed[tri],facecolors=colors,edgecolors=(.15,.17,.2,.15),linewidths=.15)
    ax.add_collection3d(surface)
    ax.set(xlim=(-10.5,10.5),ylim=(-10.5,10.5),zlim=(-3.2,1.),xlabel='X (mm)',ylabel='Y (mm)',zlabel='Z affiché (mm)')
    ax.set_box_aspect((21,21,4.2));ax.view_init(elev=23,azim=-55)
    ax.set_xticks([-10,0,10]);ax.set_yticks([-10,0,10]);ax.set_zticks([-3,-1,1]);ax.tick_params(labelsize=8)
    ax.set_title(f'{title} · déplacements ×{scale}\nt = {state["time"]:g} · UZ au centre médian : {state["center_midplane_z_mm"]*1000:.4f} µm',fontsize=11,pad=10)
    cax=fig.add_axes([.10+.49*idx,.205,.28,.02])
    cbar=fig.colorbar(plt.cm.ScalarMappable(norm=norm,cmap='viridis'),cax=cax,orientation='horizontal')
    cbar.set_label('UZ calculé (µm), couleur moyenne par facette',fontsize=9)
fig.suptitle('Plaque fictive 20 × 20 × 1 mm — surface issue des nœuds calculés',fontsize=15,y=.96)
fig.text(.5,.085,'Maillage non convergé · matériau fictif · petites déformations · aucune qualification de panneau réel',ha='center',fontsize=11,color='#9c3928')
fig.text(.5,.045,'Amplification géométrique différente pour chaque état ; couleurs en valeurs réelles. Surface facettisée, sans extrapolation des contraintes.',ha='center',fontsize=9)
args.out.parent.mkdir(exist_ok=True,parents=True)
fig.savefig(args.out,dpi=160)
