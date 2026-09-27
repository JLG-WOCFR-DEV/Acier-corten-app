"""Standalone PRO92 two-mesh sensitivity figure, never a convergence curve."""
import argparse
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--study',type=Path,required=True)
parser.add_argument('--out',type=Path,required=True)
args=parser.parse_args();study=json.loads(args.study.read_text())
if study['extraction_status']!='complete':raise ValueError('Extraction incomplète')
a,b=study['reference']['assessment'],study['candidate']['assessment']
fig,axes=plt.subplots(1,2,figsize=(10,5.2),facecolor='#faf9f5')
for ax,key,title in zip(axes,('center_loaded_z_mm','center_residual_z_mm'),('Sous pression 4 MPa','Après décharge complète')):
    values=[a[key]*1000,b[key]*1000]
    bars=ax.bar(['6 couches','8 couches'],values,color=['#80978d','#a45e3f'],width=.55)
    ax.axhline(0,color='#343a39',lw=.7)
    ax.set_title(title,fontsize=12);ax.set_ylabel('UZ au centre médian (µm)')
    ax.bar_label(bars,labels=[f'{v:.5f}' for v in values],padding=5,fontsize=10)
    ax.set_ylim(min(values)*1.18,0);ax.spines[['top','right']].set_visible(False)
changes=study['comparison']['relative_common_field_change']
fig.suptitle('Plaque fictive — sensibilité au découpage dans l’épaisseur',fontsize=14)
fig.subplots_adjust(bottom=.28,top=.82,wspace=.32)
fig.text(.5,.13,f'Écart du champ aux 17 positions communes : chargé {changes["loaded_probe_z_mm"]*100:.3f} % · résiduel {changes["residual_probe_z_mm"]*100:.3f} %',ha='center',fontsize=10)
fig.text(.5,.07,'Deux maillages non imbriqués · axes X/Y identiques · pas maximal 0,025',ha='center',fontsize=10)
fig.text(.5,.025,'Convergence globale non établie · matériau fictif · aucune qualification de panneau réel',ha='center',fontsize=10,color='#9c3928')
args.out.parent.mkdir(parents=True,exist_ok=True);fig.savefig(args.out,dpi=160)
