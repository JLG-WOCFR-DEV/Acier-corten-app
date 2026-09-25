#!/usr/bin/env python3
"""Plot printed solver increments. Requires optional matplotlib, not used by the app."""
import argparse
import hashlib
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--study', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    study = args.study
    summary = json.loads((study/'summary.json').read_text())
    protocol = json.loads((study/'protocol.json').read_text())
    if hashlib.sha256((study/'protocol.json').read_bytes()).hexdigest() != summary['protocol_sha256']:
        raise ValueError('Le protocole ne correspond pas au résumé')
    fig,axes = plt.subplots(1,2,figsize=(12,5.7),layout='constrained')
    for name,label,color in [('plastic-1mm','1 mm — plastification partielle','#a54122'),
                              ('elastic-3mm','3 mm — élastique','#126e82')]:
        result = next(r for r in summary['results'] if r['case'] == name and r['level'] == 3)
        if 'assessment' not in result:
            raise ValueError('Maillage fin sans résultat exploitable : '+name)
        job = next(j for j in protocol['jobs'] if j['id'] == result['id'])
        phases = json.loads((study/result['id']/'phases.json').read_text())
        topology = json.loads((study/result['id']/'topology.json').read_text())
        x = [topology['nodes'][str(n)][0] for n in topology['probes']]
        loads = [job['moment_Nmm']*(p['time'] if p['time']<=1 else 2-p['time']) for p in phases]
        # Only actual printed increments; no synthetic origin or residual point.
        axes[0].plot(loads,[p['probe_z_mm'][-1] for p in phases],'.-',color=color,label=label,ms=3,lw=1)
        axes[1].plot(x,phases[-1]['probe_z_mm'],'.-',color=color,label=label,ms=3,lw=1)
        curvature = job['reference']['residual_curvature_per_mm']
        axes[1].plot(x,[curvature*s*s/2 for s in x],'--',color=color,alpha=.65,lw=1)
    axes[0].set(title='Charge puis retour à moment nul',xlabel='Moment appliqué My (N·mm)',ylabel='Déplacement terminal Z (mm)')
    axes[1].set(title='Forme résiduelle après décharge',xlabel='Position X sur la bande (mm)',ylabel='Déplacement Z (mm)')
    for ax in axes:
        ax.grid(True,alpha=.2)
        ax.spines[['top','right']].set_visible(False)
        ax.legend(loc='lower left',fontsize=8)
    fig.suptitle('Flexion d’une bande fictive de 20 × 5 mm\nCalculiX C3D20R — comparaison à moment identique',fontsize=14)
    fig.supxlabel('Pointillés : référence analytique. Axes X/Z à échelles différentes.\n'
                  'Matière fictive, petites rotations. Aucun panneau réel qualifié. Statut numérique : '+summary['numerical_status'],fontsize=9)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    fig.savefig(args.out,dpi=180)


if __name__ == '__main__':
    main()
