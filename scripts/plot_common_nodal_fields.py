"""Scatter actual common midplane nodes; colors are displacement DIFFERENCES, not stress."""
import argparse
import csv
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize

parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--csv',type=Path,required=True);parser.add_argument('--out',type=Path,required=True);args=parser.parse_args()
with args.csv.open() as stream:rows=[r for r in csv.DictReader(stream) if r['phase']=='unloaded' and abs(float(r['z_mm']))<1e-10]
pairs=[('edge1-edge2','Bord 1 → 2'),('edge2-edge3','Bord 2 → 3'),('edge3-z8','Six → huit couches Z')]
norm=Normalize(0,max(abs(float(r['delta_uz_mm']))*1000 for r in rows))
fig,axes=plt.subplots(1,3,figsize=(12,4.5),layout='constrained')
for ax,(pair,label) in zip(axes,pairs):
    part=[r for r in rows if r['pair']==pair]
    points=ax.scatter([float(r['x_mm']) for r in part],[float(r['y_mm']) for r in part],
        c=[abs(float(r['delta_uz_mm']))*1000 for r in part],s=10,cmap='viridis',norm=norm)
    ax.set(title=f'{label}\n{len(part)} nœuds communs à Z = 0',xlabel='X (mm)',ylabel='Y (mm)',aspect='equal',xlim=(-10.5,10.5),ylim=(-10.5,10.5))
fig.colorbar(points,ax=axes,label='|Différence de déplacement résiduel UZ| (µm)',shrink=.75)
fig.suptitle('Diagnostic nodal après décharge — plaque fictive 20 × 20 × 1 mm\nPositions calculées uniquement ; aucune interpolation ni carte de contraintes',fontsize=12)
fig.savefig(args.out,dpi=170);plt.close(fig)
