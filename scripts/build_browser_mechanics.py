"""Build auditable DKT response bases for the browser's catalogue weight calculations.

Requested on 2026-11-16: all catalogue motifs in 3D, self weight, thickness and supports.
The published basis is a linear solve, not a fitted beam or an animation. Geometry is
prepared by the same import pipeline as the installed application. No existing project
is modified. Solver inputs and full outputs remain under the chosen work directory.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys

import numpy as np
from shapely import wkt

from oxypanel import projects
from oxypanel.mechanical import make_mesh
from oxypanel.mechanical_case import Loads, MechanicalCase, MeshSettings, Resources, file_digest
from oxypanel.mechanical_decks import constraint_rows, write_case_decks
from oxypanel.mechanical_results import aster_table, normalize
from oxypanel.motif_catalog import open_motif, read_catalog
from oxypanel.solver_runner import ASTER, execute
from oxypanel.view3d import project_view

SUPPORTS = ('clamped_bottom', 'clamped_perimeter', 'simply_supported_perimeter')
GRAVITY = 9.80665
# These densely sampled contours otherwise propagate their microscopic edge sizes
# throughout the panel. The explicit field preserves the same contour and holes.
BACKGROUND_FIELD_MOTIFS = {'atelier-gradient', 'preset-dense', 'atelier-canopee', 'atelier-canopee-lattes',
                           'atelier-ramures-dense'}


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(',', ':')))
    temporary.replace(path)


def browser_constraints(case, nodes, groups):
    rows = constraint_rows(case, nodes, groups)
    if case.support == 'simply_supported_perimeter':
        # A continuous bottom bearing carries in-plane gravity. Two point pins
        # alone create mesh-dependent 2D point-force singularities under weight.
        rows = {n: (3,) for n in groups['exterior']}
        for n in groups['bottom']:
            rows[n] = (2, 3)
        anchor = min(nodes, key=lambda n: np.linalg.norm(nodes[n]))
        rows[anchor] = (1, 2, 3)
    return rows


def adapt_nodal_table(source, destination):
    """Add the label column expected by the native reader; preserve every value.

    CREA_TABLE emits RESULTAT first, whereas POST_RELEVE_T emits INTITULE.
    The original solver table stays untouched in the batch evidence directory.
    """
    lines = []
    header = False
    for line in source.read_text().splitlines():
        if line.startswith('RESULTAT '):
            if header:
                raise ValueError('Table nodale répétée')
            header = True
            lines.append('INTITULE ' + line)
        elif line.strip() and not line.startswith('#') and header:
            lines.append('resultants ' + line)
        else:
            lines.append(line)
    if not header:
        raise ValueError('En-tête de table nodale absent')
    destination.write_text('\n'.join(lines) + '\n')


def batch_bases(mesh, base, folder, thickness=3., precise_reactions=False):
    """Six independent cases share one Aster startup and the same checked mesh."""
    if any(abs(p[2]) > 1e-12 for p in mesh['nodes'].values()):
        raise ValueError('La recombinaison et le repère commun nécessitent un panneau plan')
    folder.mkdir(parents=True, exist_ok=True)
    commands, exports, cases = [], [], []
    header = None
    for support in SUPPORTS:
        for axis in ('y', 'z'):
            case = replace(base, thickness_mm=thickness, support=support,
                           loads=Loads(gravity_m_s2=(0, -GRAVITY, 0) if axis == 'y' else (0, 0, -GRAVITY)))
            i = len(cases)
            case_dir = folder / f'{support}-{axis}'
            if case_dir.exists() and json.loads((case_dir / 'case.json').read_text()) != json.loads(json.dumps(case.to_dict())):
                raise ValueError('Cas en cache incompatible ; utiliser un nouveau répertoire de calcul')
            if not case_dir.exists():
                write_case_decks(case, mesh, case_dir)
            comm = (case_dir / 'panel.comm').read_text()
            if header is None:
                header = comm.split('load =')[0].replace('EPAIS=', 'ANGL_REP=(0.0,0.0), EPAIS=')
                shutil.copyfile(case_dir / 'panel.mail', folder / 'panel.mail')
            body = 'load =' + comm.split('load =', 1)[1].split('FIN()')[0]
            # All shells have the same explicitly fixed X/Y frame. CALC_CHAMP's
            # nodal average equals POST_RELEVE_T's ELNO average (checked component
            # by component), avoiding its quadratic extraction cost on dense motifs.
            body = body.replace('EFGE_ELNO', 'EFGE_NOEU')
            body = re.sub(r'^stress = POST_RELEVE_T\(ACTION=_F\(.*$', lambda m: m.group(0).replace(
                'POST_RELEVE_T(ACTION=', 'CREA_TABLE(RESU=').replace("OPERATION='EXTRACTION', ", ''), body, flags=re.M)
            constrained = browser_constraints(case, {int(n): p for n, p in mesh['nodes'].items()}, mesh['groups'])
            loads = json.loads((case_dir / 'loads.json').read_text())
            loads['aster_constraints'] = {str(n): list(ds) for n, ds in constrained.items()}
            save(case_dir / 'loads.json', loads)
            body = body.replace("GROUP_NO='FIXED'", 'NOEUD=' + repr(tuple(f'N{n}' for n in constrained)))
            components = ('DX', 'DY', 'DZ', 'DRX', 'DRY', 'DRZ')
            # For a flat DKT shell the two blocks are independent. Eliminate the
            # unloaded block and the fictitious drilling rotation exactly.
            inactive = {3, 4, 5, 6} if axis == 'y' else {1, 2, 6}
            boundary = "_F(GROUP_NO='ALLN'," + ','.join(
                components[d-1]+'=0.' for d in sorted(inactive)) + ')'
            for n, ds in constrained.items():
                active = sorted(set(ds)-inactive)
                if active:
                    boundary += ",_F(NOEUD='N%d',%s)" % (n, ','.join(components[d-1]+'=0.' for d in active))
            # Exact Dirichlet elimination avoids ill-scaled Lagrange multiplier rows;
            # physical constraints and reaction checks are unchanged.
            traction = case.surface_traction()
            body = (f'fixed = AFFE_CHAR_CINE(MODELE=model, MECA_IMPO=({boundary},))\n'
                    "load = AFFE_CHAR_MECA(MODELE=model, FORCE_COQUE=_F(TOUT='OUI', "
                    f'FX={traction[0]!r}, FY={traction[1]!r}, FZ={traction[2]!r}))\nres ='
                    + body.split('\nres =', 1)[1])
            body = body.replace('EXCIT=_F(CHARGE=load)', 'EXCIT=(_F(CHARGE=load),_F(CHARGE=fixed))')
            # Solve the SPD blocks with an independently checked residual. MUMPS
            # remains the double-precision preconditioner, with no rank compression.
            body = body.replace("METHODE='MUMPS', POSTTRAITEMENTS='FORCE', RESI_RELA=1e-6",
                                "METHODE='GCPC', PRE_COND='LDLT_DP', RENUM='METIS', RESI_RELA=1e-10, NMAX_ITER=1000")
            body += ("\nequilibrium = POST_RELEVE_T(ACTION=_F(OPERATION='EXTRACTION', INTITULE='equilibrium', "
                     "RESULTAT=res, NOM_CHAM='REAC_NODA', TOUT_CMP='OUI', GROUP_NO='ALLN'))\n"
                     "IMPR_TABLE(TABLE=equilibrium, UNITE=83,)\n")
            if precise_reactions:
                for name in ('reac', 'equilibrium'):
                    body = body.replace(f'IMPR_TABLE(TABLE={name},', f"IMPR_TABLE(TABLE={name}, FORMAT_R='E25.16',")
            for variable in ('fixed', 'load', 'res', 'disp', 'reac', 'stress', 'equilibrium'):
                body = re.sub(r'\b' + variable + r'\b', variable + str(i), body)
            for offset, name in enumerate(('displacements', 'reactions', 'resultants', 'equilibrium')):
                old_unit, unit = 80 + offset, 40 + 4*i + offset
                body = body.replace(f'UNITE={old_unit},', f'UNITE={unit},')
                basename = f'aster-{name}.txt' if i == 0 else f'case-{i}-{name}.txt'
                exports.append(f'F libr {basename} R {unit}')
            commands.append(body)
            cases.append((case, case_dir, support, axis))
    (folder / 'panel.comm').write_text(header + '\n'.join(commands) + '\nFIN()\n')
    (folder / 'panel.export').write_text('\n'.join([
        'P actions make_etude', 'P version stable', 'P mode interactif',
        f'P memory_limit {max(256, base.resources.memory_mb-512)}',
        f'P time_limit {int(base.resources.timeout_seconds-15)}',
        'F comm panel.comm D 1', 'F mmed panel.mail D 20', 'F mess panel.mess R 6', *exports, '']))
    if not (folder / 'aster/run.json').exists():
        outcome = execute(folder, 'aster', base.resources)
    else:
        outcome = json.loads((folder / 'aster/run.json').read_text())
        if outcome.get('input_sha256') != {f: file_digest(folder / f) for f in ('panel.comm', 'panel.mail', 'panel.export')}:
            raise ValueError('Calcul en cache incompatible ; utiliser un nouveau répertoire de calcul')
    if outcome['execution_status'] != 'completed':
        raise ValueError('Code_Aster : ' + outcome.get('reason', outcome['execution_status']))
    ids = sorted(int(n) for n in mesh['nodes'])
    nodes = {int(n): p for n, p in mesh['nodes'].items()}
    bases = {}
    for i, (case, case_dir, support, axis) in enumerate(cases):
        dest = case_dir / 'aster'
        dest.mkdir(exist_ok=True)
        for name in ('displacements', 'reactions', 'resultants'):
            basename = f'aster-{name}.txt' if i == 0 else f'case-{i}-{name}.txt'
            if name == 'resultants':
                adapt_nodal_table(folder / 'aster' / basename, dest / f'aster-{name}.txt')
            else:
                shutil.copyfile(folder / 'aster' / basename, dest / f'aster-{name}.txt')
        summary, fields = normalize(case, mesh, case_dir, 'aster')
        summary['stress_method'] = 'EFGE_NOEU, moyenne nodale dans le repère commun X/Y ; contraintes planes N/t ± 6M/t²'
        save(case_dir / 'summary.json', summary)
        if summary['numerical_status'] != 'satisfactory':
            raise ValueError(f'Équilibre non vérifié : {support}/{axis}')
        constraints = browser_constraints(case, nodes, mesh['groups'])
        filename = 'aster-equilibrium.txt' if i == 0 else f'case-{i}-equilibrium.txt'
        reactions = aster_table(folder / 'aster' / filename, ('DX', 'DY', 'DZ', 'DRX', 'DRY', 'DRZ'), nodes)
        free = np.array([[0. if d+1 in constraints.get(n, ()) else r[d] for d in range(6)]
                         for n, r in reactions.items()])
        scale = summary['balance']['force_scale_N']
        free_force_error = float(np.linalg.norm(free[:, :3]) / scale)
        free_moment_error = float(np.linalg.norm(free[:, 3:]) / (scale * np.hypot(case.width_mm, case.height_mm)))
        if max(free_force_error, free_moment_error, summary['balance']['relative_force_error'],
               summary['balance']['relative_moment_error']) > 1e-5:
            raise ValueError(f'Résidu physique non vérifié : {support}/{axis}')
        bases.setdefault(support, {'status': 'available', 'constraints': [
            [ids.index(n), list(dofs)] for n, dofs in constraints.items()]})[axis] = {
                'displacements_mm': [fields['displacements_mm'][n] for n in ids],
                'resultants': [fields['stresses']['values'][n][:6] for n in ids],
                'reaction_force_N': summary['reaction_force_N'],
                'reaction_moment_Nmm': summary['reaction_moment_Nmm'],
                'balance': summary['balance'],
                'free_dof_equilibrium': {'relative_force_error': free_force_error,
                                         'relative_moment_error': free_moment_error, 'tolerance': 1e-5},
            }
    lookup = {n: i for i, n in enumerate(ids)}
    return {'positions_mm': [nodes[n] for n in ids],
            'triangles': [[lookup[n] for n in t] for t in mesh['triangles']], 'responses': bases}


def build_entry(row, work, out, mesh_size=None, geometry_only=False, local_size=None, precise_reactions=False):
    if local_size is None and row['id'] in BACKGROUND_FIELD_MOTIFS:
        local_size = min(8., mesh_size or 8.)
    # Strong opposing bearing reactions need more than the solver's default six
    # printed significant digits for the independent 1e-5 equilibrium test.
    precise_reactions = precise_reactions or row['id'] == 'atelier-piquet-graminees'
    folder = work / row['id']
    folder.mkdir(parents=True, exist_ok=True)
    project = folder / 'project'
    if not (project / 'project.json').exists():
        open_motif(project, row['id'])
    _, state = projects.load(project)
    if not state['active_revision']:
        projects.analyze_project(project)
    _, state = projects.load(project)
    _, revision, _ = projects.active(project, state)
    panels = []
    for panel in range(1, row['panels']+1):
        geometry = project_view(project, panel)
        source = revision / f'panel-{panel:02d}.wkt'
        shape = wkt.loads(source.read_text())
        item = {'panel': panel, 'geometry': geometry, 'geometry_sha256': file_digest(source),
                'area_mm2': shape.area, 'centroid_mm': [shape.centroid.x, row['panelHeightMm']-shape.centroid.y, 0]}
        panels.append(item)
        if geometry_only:
            item['status'] = 'preparing'
            continue
        if shape.geom_type != 'Polygon':
            item.update(status='unsupported', reason='Des morceaux de métal sont détachés et sans appui. Aucun équilibre statique sous leur poids propre.')
            continue
        dest = folder / f'panel-{panel}'
        dest.mkdir(exist_ok=True)
        # SVG sampling creates nearly collinear, microscopic edges. Bound the contour
        # discretization explicitly; preserve every hole and the original viewer geometry.
        for contour_tolerance in (.05, .025, .0125, .00625, 0.):
            calculation = shape.simplify(contour_tolerance, preserve_topology=True)
            area_error = abs(calculation.area-shape.area)/shape.area
            contour_distance = calculation.hausdorff_distance(shape)
            if (calculation.geom_type == 'Polygon' and calculation.is_valid and
                    len(calculation.interiors) == len(shape.interiors) and area_error <= .0005 and
                    contour_distance <= .050001):
                break
        else:
            raise ValueError('Discrétisation du contour non conforme aux limites annoncées')
        calculation_source = dest / 'calculation.wkt'
        calculation_source.write_text(calculation.wkt)
        item.update(calculation_area_mm2=calculation.area,
                    contour_tolerance_mm=contour_tolerance, contour_distance_mm=contour_distance,
                    contour_area_relative_error=area_error,
                    calculation_geometry_sha256=file_digest(calculation_source))
        size = mesh_size or max(8., min(row['panelWidthMm'], row['panelHeightMm']) / 18)
        case = MechanicalCase(row['title'], str(calculation_source), row['panelWidthMm'], row['panelHeightMm'], 3,
                              'clamped_bottom', Loads(gravity_m_s2=(0, -GRAVITY, 0)),
                              mesh=MeshSettings(size_mm=size, timeout_seconds=300, contour_order='canonical_v1',
                                                local_size_mm=local_size, refine_distance_mm=12. if local_size else 20.,
                                                size_source_policy='background_field' if local_size else 'legacy'),
                              resources=Resources(cpus=2, memory_mb=6144, timeout_seconds=600),
                              aster_postprocessing='force')
        try:
            cached = dest / 'accepted-mesh.json'
            if cached.exists():
                mesh = json.loads(cached.read_text())
                quality = mesh['quality']
                if (quality['target_size_mm'] != size or quality.get('local_size_mm') != local_size or quality['contour_order']['input_wkb_sha256'] !=
                        hashlib.sha256(calculation.wkb).hexdigest()):
                    raise ValueError('Maillage en cache incompatible ; utiliser un nouveau répertoire de calcul')
            else:
                mesh, _ = make_mesh(case, calculation_source, dest)
                save(cached, mesh)
            item.update(batch_bases(mesh, case, dest / ('basis-gcpc-v6-precise' if precise_reactions else 'basis-gcpc-v6'),
                                    precise_reactions=precise_reactions))
            item.update(status='available', mesh_quality=mesh['quality'])
        except (ValueError, OSError, RuntimeError) as exc:
            item.update(status='failed', reason=str(exc))
            print(json.dumps({'id': row['id'], 'panel': panel, 'error': str(exc)}, ensure_ascii=False), flush=True)
    value = {'schema_version': 1, 'kind': 'BrowserSelfWeightModel', 'motif_id': row['id'],
             'source_sha256': row['sourceSha256'], 'title': row['title'], 'reference_thickness_mm': 3,
             'material': {'E_MPa': 210000, 'poisson': .3, 'density_kg_m3': 7850},
             'gravity_m_s2': GRAVITY, 'solver': 'Code_Aster DKT', 'solver_image': ASTER,
             'solver_controls': {'method': 'GCPC', 'preconditioner': 'LDLT_DP', 'relative_residual': 1e-10,
                                 'physical_equilibrium_tolerance': 1e-5, 'planar_blocks_separated': True},
             'support_model': 'simple_perimeter_with_continuous_bottom_in_plane_bearing_v1',
             'load_model': 'uniform_shell_traction_rho_t_g_on_metal_only',
             'resultant_frame': 'global_XY_matching_flat_shell_axes',
             'panels': panels}
    save(out / f'{row["id"]}.json', value)
    print(json.dumps({'id': row['id'], 'panels': [p['status'] for p in panels]}, ensure_ascii=False), flush=True)
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--id', action='append')
    parser.add_argument('--exclude-id', action='append', default=[])
    parser.add_argument('--work', type=Path, default=Path('output/browser-mechanics'))
    parser.add_argument('--out', type=Path, default=Path('desktop/public/browser-mechanics'))
    parser.add_argument('--mesh-size', type=float)
    parser.add_argument('--local-size', type=float, help='Explicit boundary size field; use a fresh work directory')
    parser.add_argument('--precise-reactions', action='store_true', help='Export reactions with 17 significant digits')
    parser.add_argument('--geometry-only', action='store_true')
    parser.add_argument('--jobs', type=int, choices=(1, 2, 3, 4), default=1)
    args = parser.parse_args()
    rows = read_catalog()['entries']
    if args.id:
        rows = [r for r in rows if r['id'] in args.id]
        if len(rows) != len(set(args.id)):
            parser.error('Identifiant de motif inconnu')
    rows = [r for r in rows if r['id'] not in args.exclude_id]
    args.work.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        futures = [pool.submit(build_entry, row, args.work, args.out, args.mesh_size, args.geometry_only,
                               args.local_size, args.precise_reactions) for row in rows]
        for future in futures:
            future.result()


if __name__ == '__main__':
    sys.exit(main())
