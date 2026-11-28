"""Prepare compatible membrane relaxation modes for the browser Ritz model.

No nonlinear solution is fitted or rescaled. One transverse DKT response and
two membrane fields form a deliberately limited three-coordinate trial space.
Units: mm, N, MPa. Original linear resources remain unchanged.
"""
import argparse
import hashlib
import json
import time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve
from oxypanel.mechanical_case import Resources, file_digest
from oxypanel.solver_runner import execute

ROOT = Path(__file__).resolve().parents[1]


def native_curvatures(panel, material, thickness, folder):
    """Unsmooth DKT moments at its three in-plane Gauss points, common X/Y frame."""
    folder.mkdir(parents=True, exist_ok=True)
    nodes, triangles = panel['positions_mm'], panel['triangles']
    mail = ['TITRE', 'Browser Ritz curvature extraction', 'FINSF', 'COOR_3D']
    mail += [f'N{i+1} ' + ' '.join(map(str, p)) for i, p in enumerate(nodes)]
    mail += ['FINSF', 'TRIA3']
    mail += [f'M{i+1} ' + ' '.join(f'N{n+1}' for n in tri) for i, tri in enumerate(triangles)]
    mail += ['FINSF', 'GROUP_MA', 'PLATE']
    mail += [f'M{i+1}' for i in range(len(triangles))]
    mail += ['FINSF', 'GROUP_NO', 'ALLN']
    mail += [f'N{i+1}' for i in range(len(nodes))]
    mail += ['FINSF', 'FIN']
    (folder/'panel.mail').write_text('\n'.join(mail)+'\n')
    comm = [
        'DEBUT()', "mesh=LIRE_MAILLAGE(FORMAT='ASTER',UNITE=20)",
        "model=AFFE_MODELE(MAILLAGE=mesh,AFFE=_F(TOUT='OUI',PHENOMENE='MECANIQUE',MODELISATION='DKT'))",
        f"steel=DEFI_MATERIAU(ELAS=_F(E={material['E_MPa']},NU={material['poisson']}))",
        "mat=AFFE_MATERIAU(MAILLAGE=mesh,AFFE=_F(TOUT='OUI',MATER=steel))",
        f"shell=AFFE_CARA_ELEM(MODELE=model,COQUE=_F(GROUP_MA='PLATE',ANGL_REP=(0.,0.),EPAIS={thickness}))",
    ]
    exports = []
    for i, (support, response) in enumerate(panel['responses'].items()):
        bc = ["_F(GROUP_NO='ALLN',DX=0.,DY=0.,DRZ=0.)"]
        for node, ds in response['constraints']:
            active = [d for d in ds if d in (3, 4, 5)]
            if active:
                names = ['DX', 'DY', 'DZ', 'DRX', 'DRY', 'DRZ']
                bc.append(f"_F(NOEUD='N{node+1}'," + ','.join(names[d-1]+'=0.' for d in active) + ')')
        traction = -material['density_kg_m3']*1e-9*thickness*9.80665
        comm += [
            f"fix{i}=AFFE_CHAR_CINE(MODELE=model,MECA_IMPO=({','.join(bc)},))",
            f"load{i}=AFFE_CHAR_MECA(MODELE=model,FORCE_COQUE=_F(TOUT='OUI',FZ={traction}))",
            f"r{i}=MECA_STATIQUE(MODELE=model,CHAM_MATER=mat,CARA_ELEM=shell,EXCIT=(_F(CHARGE=fix{i}),_F(CHARGE=load{i})),SOLVEUR=_F(METHODE='GCPC',PRE_COND='LDLT_DP',RENUM='METIS',RESI_RELA=1e-10,NMAX_ITER=1000))",
            f"r{i}=CALC_CHAMP(reuse=r{i},RESULTAT=r{i},CONTRAINTE='EFGE_ELGA',FORCE='REAC_NODA')",
            f"tab{i}=CREA_TABLE(RESU=_F(RESULTAT=r{i},NOM_CHAM='EFGE_ELGA',GROUP_MA='PLATE',NOM_CMP=('MXX','MYY','MXY')))",
            f"IMPR_TABLE(TABLE=tab{i},UNITE={40+i},FORMAT_R='E25.16')",
            f"u{i}=POST_RELEVE_T(ACTION=_F(RESULTAT=r{i},OPERATION='EXTRACTION',INTITULE='displacements',NOM_CHAM='DEPL',GROUP_NO='ALLN',NOM_CMP=('DZ',)))",
            f"IMPR_TABLE(TABLE=u{i},UNITE={50+i},FORMAT_R='E25.16')",
        ]
        exports += [f'F libr {support}-moments.txt R {40+i}',
                    f'F libr {"aster-displacements.txt" if i==0 else support+"-displacements.txt"} R {50+i}']
    comm += ["rf=POST_RELEVE_T(ACTION=_F(RESULTAT=r0,OPERATION='EXTRACTION',INTITULE='reactions',NOM_CHAM='REAC_NODA',GROUP_NO='ALLN',NOM_CMP=('DZ',)))",
             "IMPR_TABLE(TABLE=rf,UNITE=60,FORMAT_R='E25.16')", 'FIN()']
    (folder/'panel.comm').write_text('\n'.join(comm)+'\n')
    (folder/'panel.export').write_text('\n'.join([
        'P actions make_etude', 'P version stable', 'P mode interactif',
        'P memory_limit 5632', 'P time_limit 585', 'F comm panel.comm D 1',
        'F mmed panel.mail D 20', 'F mess panel.mess R 6',
        *exports, 'F libr aster-reactions.txt R 60', '']))
    digests = {n: file_digest(folder/n) for n in ('panel.comm', 'panel.mail', 'panel.export')}
    run_path = folder/'aster/run.json'
    run = json.loads(run_path.read_text()) if run_path.exists() else {}
    if run.get('input_sha256') != digests or not run.get('completed_without_solver_error'):
        if (folder/'aster').exists():
            (folder/'aster').rename(folder/f'previous-{time.time_ns()}')
        run = execute(folder, 'aster', Resources(cpus=2, memory_mb=6144, timeout_seconds=600))
    if not run.get('completed_without_solver_error'):
        raise ValueError(run)
    result = {}
    for support in panel['responses']:
        header = None
        values = np.full((len(triangles), 3, 3), np.nan)
        for line in (folder/f'aster/{support}-moments.txt').read_text().splitlines():
            row = line.split()
            if row and row[0] == 'RESULTAT':
                header = row
            elif row and not line.startswith('#') and header:
                elem = int(row[header.index('MAILLE')].lstrip('M'))-1
                point = int(row[header.index('POINT')])-1
                if not np.isnan(values[elem, point]).all():
                    raise ValueError('Repeated Gauss point')
                values[elem, point] = [float(row[header.index(c)]) for c in ('MXX', 'MYY', 'MXY')]
        if not np.isfinite(values).all():
            raise ValueError('Incomplete native curvatures')
        result[support] = values
    return result


def prepare(panel, material, thickness, folder):
    moments_native = native_curvatures(panel, material, thickness, folder)
    points = np.asarray(panel['positions_mm'])[:, :2]
    triangles = np.asarray(panel['triangles'], dtype=int)
    p = points[triangles]
    cross = ((p[:, 1, 0] - p[:, 0, 0]) * (p[:, 2, 1] - p[:, 0, 1])
             - (p[:, 2, 0] - p[:, 0, 0]) * (p[:, 1, 1] - p[:, 0, 1]))
    area = np.abs(cross) / 2
    if np.any(area <= 0):
        raise ValueError('Degenerate triangle')
    dx = (p[:, [1, 2, 0], 1] - p[:, [2, 0, 1], 1]) / cross[:, None]
    dy = (p[:, [2, 0, 1], 0] - p[:, [1, 2, 0], 0]) / cross[:, None]
    b = np.zeros((len(triangles), 3, 6))
    b[:, 0, 0::2] = dx
    b[:, 1, 1::2] = dy
    b[:, 2, 0::2] = dy
    b[:, 2, 1::2] = dx
    nu = material['poisson']
    c = np.array([[1, nu, 0], [nu, 1, 0], [0, 0, (1-nu)/2]]) / (1-nu*nu)
    dofs = (triangles[:, :, None]*2 + np.arange(2)).reshape(-1, 6)
    k = np.einsum('nji,jk,nkl,n->nil', b, c, b, area)
    matrix = coo_matrix((k.ravel(), (np.repeat(dofs, 6, axis=1).ravel(),
                                     np.tile(dofs, (1, 6)).ravel())),
                        shape=(len(points)*2, len(points)*2)).tocsr()
    result = {}
    e = material['E_MPa']
    gravity_traction = -material['density_kg_m3']*1e-9*thickness*9.80665
    for support, response in panel['responses'].items():
        uz = np.asarray(response['z']['displacements_mm'])[:, 2]
        amplitude = np.max(np.abs(uz))
        phi = uz / amplitude
        gx = (dx*phi[triangles]).sum(axis=1)
        gy = (dy*phi[triangles]).sum(axis=1)
        h = np.column_stack((gx*gx/2, gy*gy/2, gx*gy))
        force_local = -np.einsum('nji,jk,nk,n->ni', b, c, h, area)
        force = np.zeros(len(points)*2)
        np.add.at(force, dofs.ravel(), force_local.ravel())
        fixed = [2*node+d-1 for node, ds in response['constraints'] for d in ds if d in (1, 2)]
        free = np.setdiff1d(np.arange(len(force)), fixed)
        relaxation = np.zeros_like(force)
        relaxation[free] = spsolve(matrix[free][:, free], force[free])
        residual = np.linalg.norm((matrix @ relaxation - force)[free]) / np.linalg.norm(force[free])
        if not np.isfinite(residual) or residual > 1e-7:
            raise ValueError(f'Membrane relaxation residual {residual}')
        relaxation = relaxation.reshape(-1, 2)
        normalization = np.max(np.linalg.norm(relaxation, axis=1))
        relaxation /= normalization
        # Independent work comparison, never a hidden stiffness calibration.
        moments = moments_native[support] / amplitude
        curvature = np.linalg.solve(c*e, moments.reshape(-1, 3).T).T.reshape(-1, 3, 3) * 12/thickness**3
        kb = np.einsum('npi,ij,npj,n->', curvature, c*e, curvature, area/3)*thickness**3/12
        work = np.sum(area*phi[triangles].mean(axis=1))*gravity_traction
        bending_error = abs(kb*amplitude/work - 1)
        uy = np.asarray(response['y']['displacements_mm'])[:, :2]
        strain = np.einsum('nij,nj->ni', b, uy[triangles].reshape(-1, 6))
        km = np.einsum('ni,ij,nj,n->', strain, c*e, strain, area)*thickness
        membrane_work = np.sum(area*uy[triangles, 1].mean(axis=1))*gravity_traction
        membrane_error = abs(km/membrane_work-1)
        result[support] = {
            'relaxation_mm': [[float(f'{v:.11g}') for v in row] for row in relaxation],
            'relaxation_amplitude_per_mm2': float(normalization),
            'curvature_per_mm': np.array([float(f'{v:.9g}') for v in curvature.ravel()]).reshape(-1, 9).tolist(),
            'membrane_residual': float(residual),
            'bending_work_error': float(bending_error),
            'membrane_work_error': float(membrane_error),
        }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--id', action='append')
    parser.add_argument('--jobs', type=int, default=2)
    args = parser.parse_args()
    folder = ROOT/'desktop/public/browser-nonlinear'
    folder.mkdir(exist_ok=True)
    def build(path):
        if args.id and path.stem not in args.id:
            return
        raw = path.read_bytes()
        data = json.loads(raw)
        output = {
            'schema_version': 1, 'kind': 'BrowserRitzRelaxation', 'motif_id': data['motif_id'],
            'source_sha256': data['source_sha256'],
            'linear_model_sha256': hashlib.sha256(raw).hexdigest(),
            'panels': [],
        }
        errors = []
        for panel in data['panels']:
            item = {'panel': panel['panel'], 'status': panel['status']}
            if panel['status'] == 'available':
                item['responses'] = prepare(panel, data['material'], data['reference_thickness_mm'],
                                            ROOT/f'output/nonlinear-weight/native/{path.stem}/{panel["panel"]}')
                errors.extend(max(s['bending_work_error'], s['membrane_work_error'])
                              for s in item['responses'].values())
            output['panels'].append(item)
        for item in output['panels']:
            for support, basis in item.get('responses', {}).items():
                resource = {k: v for k, v in output.items() if k != 'panels'}
                resource.update(kind='BrowserRitzBasis', panel=item['panel'], support=support, basis=basis)
                encoded = json.dumps(resource, separators=(',', ':'), allow_nan=False)+'\n'
                if len(encoded.encode()) > 25*1024*1024:
                    raise ValueError('Resource too large for static hosting')
                (folder/f'{path.stem}-{item["panel"]}-{support}.json').write_text(encoded)
        # Remove only the obsolete artifact created by the first local preparation.
        (folder/path.name).unlink(missing_ok=True)
        print(path.stem, 'max_work_error', max(errors, default=0), flush=True)
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        list(pool.map(build, sorted((ROOT/'desktop/public/browser-mechanics').glob('*.json'))))


if __name__ == '__main__':
    main()
