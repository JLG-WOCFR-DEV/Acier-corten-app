"""Render saved PRO119 profiles; no solver or field interpolation."""
import argparse
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def render(source, out):
    s=json.loads(source.read_text())
    if s['id']!='PRO119-THICKNESS-PROFILES-v1' or s['source_pair_status']!='insufficient':
        raise ValueError('Diagnostic PRO119 insuffisant requis')
    fig,axes=plt.subplots(2,2,figsize=(12,8),layout='constrained')
    colors=('#166b8c','#bd571c')
    for (role,label),color in zip((('reference_z8','8 couches'),('candidate_z16','16 couches')),colors):
        phase=s['profiles'][role][1]
        if phase['time']!=2.:raise ValueError('Fin de décharge requise')
        bins=phase['bins']
        mids=[];means=[];peaks=[];stress=[]
        for lo,hi in zip(s['z_boundaries_mm'],s['z_boundaries_mm'][1:]):
            group=[b for b in bins if b['z_limits_mm']==[lo,hi]]
            mids.append((lo+hi)/2)
            means.append(sum(b['peeq_integral_mm3'] for b in group)/sum(b['quadrature_volume_mm3'] for b in group))
            peaks.append(max(b['max_peeq'] for b in group))
            interior=next(b for b in group if b['max_xy_limits_mm']==[0.,7.5])
            stress.append(interior['mean_stress_MPa'][0])
        axes[0,1].plot(mids,means,'o-',color=color,label=label)
        axes[1,0].plot(mids,peaks,'o-',color=color,label=label)
        axes[1,1].plot(mids,stress,'o-',color=color,label=label)
    central=s['center_profiles'][1]['points']
    if s['center_profiles'][1]['phase']!='unloaded':raise ValueError('Profil de décharge requis')
    for key,label,color in zip(('reference_u_mm','candidate_u_mm'),('8 couches','16 couches'),colors):
        axes[0,0].plot([p['z_mm'] for p in central],[1000*p[key][2] for p in central],'o-',color=color,label=label,markersize=3)
    titles=('Déplacement résiduel au centre','Plasticité moyenne par tranche, quart entier',
            'Maximum de plasticité par tranche*','Contrainte moyenne dans la région intérieure**')
    units=('UZ (µm)','PEEQ moyenne (sans unité)','PEEQ maximale (sans unité)','Sxx (MPa)')
    for ax,title,unit in zip(axes.flat,titles,units):
        ax.set(title=title,xlabel='Position Z dans l’épaisseur (mm)',ylabel=unit)
        ax.grid(alpha=.2);ax.legend(frameon=False);ax.ticklabel_format(axis='y',useOffset=False)
    fig.suptitle('PRO119 — après décharge, plaque fictive de 1 mm\nSensibilité en épaisseur insuffisante : écart de déplacement 1,635 %',fontsize=15)
    fig.supxlabel('* Points de Gauss différents : maxima descriptifs.  ** max(X,Y) ≤ 7,5 mm dans le quart.\nProfils diagnostiques ; ni convergence globale ni qualification physique.',fontsize=10)
    fig.savefig(out,dpi=140)
    plt.close(fig)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    args=p.parse_args();render(args.source,args.out)
