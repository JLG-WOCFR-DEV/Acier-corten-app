"""Plot a completed PRO88 diagnostic; no solver, interpolation or extrapolation."""
import argparse
import json
import math
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--study', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    study = json.loads(args.study.read_text())
    curve = study['curve']
    if curve is None or len(curve['levels']) != 3:
        raise ValueError('Trois niveaux réellement extraits sont requis')
    levels = curve['levels']
    elements = [math.prod(row['mesh']) for row in levels]
    fig, axes = plt.subplots(1,2,figsize=(12,6),facecolor='#faf9f5')
    fig.subplots_adjust(left=.10,right=.97,top=.77,bottom=.28,wspace=.30)
    for ax,field,title,color in zip(axes,('center_loaded_z_mm','center_residual_z_mm'),
            ('Sous pression 4 MPa','Après décharge complète'),('#476851','#985b35')):
        values = [row[field]*1000 for row in levels]
        ax.plot(elements,values,'o-',color=color,lw=2)
        ax.margins(x=.12,y=.28)
        for x,y in zip(elements,values):
            ax.annotate(f'{y:.4f}',(x,y),xytext=(0,11),textcoords='offset points',ha='center',fontsize=10)
        ax.set(title=title,xlabel='Nombre d’éléments C3D20',ylabel='UZ au centre médian (µm)')
        ax.set_xticks(elements)
        ax.grid(alpha=.2)
    last = curve['variations'][-1]['relative_field_change']
    label = 'Critère local satisfait' if study['edge_convergence_status']=='edge_displacement_criterion_met' else 'Critère local non satisfait'
    fig.suptitle('Raffinement des cellules de bord — pas de charge 0,025',fontsize=16,y=.97)
    fig.text(.5,.87,'Plaque fictive 20 × 20 × 1 mm · seules les cellules extérieures X/Y changent',ha='center',fontsize=11)
    fig.text(.5,.16,f'{label} : variation du champ commun chargé {last["loaded"]:.2%} ; résiduel {last["residual"]:.2%} (seuil 1 %)',ha='center',fontsize=11)
    fig.text(.5,.10,'Variations évaluées sur 17 positions physiques ; valeurs des courbes au centre uniquement.',ha='center',fontsize=10)
    fig.text(.5,.045,'Maillage intérieur et épaisseur inchangés · aucune convergence globale ni qualification physique',ha='center',fontsize=10,color='#923c29')
    args.out.parent.mkdir(parents=True,exist_ok=True)
    fig.savefig(args.out,dpi=160)


if __name__ == '__main__':
    main()
