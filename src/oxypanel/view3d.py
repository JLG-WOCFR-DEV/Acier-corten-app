"""Read-only visualization payloads; original results and manifests stay untouched.

DKT: nodal plane-stress von Mises reconstructed separately at both faces.
S6: maximum von Mises over the nine Gauss points, constant per original element.
The latter is an envelope through the thickness, not a face extrapolation.
"""
import math
import numpy as np
import shapely
from shapely import wkt
from . import projects
from .mechanical_case import digest, file_digest, read_json
from .mechanical_study import verified_json
from .model import InputError


STANDARD_GRAVITY = 9.80665
# Tile side for the viewer's local triangulation: one earcut over thousands of holes is
# quadratic, while a few dozen holes per tile stay instant.
TILE_MM = 150


def grid(low, high, size=TILE_MM):
    count = max(1, math.ceil((high - low) / size - 1e-9))
    return np.linspace(low, high, count + 1)


def tile_polygons(geometry, size=TILE_MM):
    """Exact pieces of the geometry cut along a regular grid, with the grid lines.

    Columns are cut first and each column into rows, so every clip only reads one column.
    """
    x0, y0, x1, y1 = geometry.bounds
    xs, ys = grid(x0, x1, size), grid(y0, y1, size)
    pieces = []
    for left, right in zip(xs[:-1], xs[1:]):
        column = shapely.clip_by_rect(geometry, left, y0, right, y1)
        for bottom, top in zip(ys[:-1], ys[1:]):
            parts = shapely.get_parts(shapely.clip_by_rect(column, left, bottom, right, top))
            pieces.extend(p for p in parts if p.geom_type == 'Polygon' and p.area > 0)
    return pieces, xs, ys


def vectors(values, length):
    a = np.asarray(values, dtype=float)
    if a.ndim != 2 or a.shape[1] != length or not np.isfinite(a).all():
        raise InputError('Champ 3D incomplet ou non fini')
    return a


def von_mises(values):
    sx, sy, sz, xy, xz, yz = vectors(values, 6).T
    return np.sqrt(.5*((sx-sy)**2+(sy-sz)**2+(sz-sx)**2)+3*(xy**2+xz**2+yz**2))


def mesh_payload(mesh, fields, solver, thickness):
    triangles = mesh['triangles']
    if not triangles or len(triangles) > 200000 or any(len(t) != 3 for t in triangles):
        raise InputError('Maillage 3D absent ou trop volumineux (200 000 triangles maximum)')
    tags = sorted({tag for tri in triangles for tag in tri})
    nodes = vectors([mesh['nodes'][str(n)] for n in tags], 3)
    # Refuse mismatched mesh/field coordinates instead of misplacing the colors.
    field_nodes = vectors([fields['nodes_mm'][str(n)] for n in tags], 3)
    if not np.allclose(nodes, field_nodes, atol=1e-8, rtol=0):
        raise InputError('Le champ et le maillage 3D ne correspondent pas')
    displacements = vectors([fields['displacements_mm'][str(n)] for n in tags], 3)
    lookup = {tag:i for i,tag in enumerate(tags)}
    indices = [[lookup[n] for n in tri] for tri in triangles]
    stress = fields['stresses']
    values = stress['values']
    if solver == 'aster':
        if stress['components'] != ['NXX','NYY','NXY','MXX','MYY','MXY','QX','QY']:
            raise InputError('Convention DKT non prise en charge en 3D')
        raw = vectors([values[str(n)] for n in tags], 8)
        faces = []
        for sign in (1, -1):
            x,y,xy = (raw[:,:3]/thickness+sign*6*raw[:,3:6]/thickness**2).T
            faces.append(von_mises(np.column_stack([x,y,x*0,xy,x*0,x*0])).tolist())
        stress_data = {'location':'node_faces', 'top_MPa':faces[0], 'bottom_MPa':faces[1],
                      'display_method':'Faces +Z et −Z : von Mises de N/t ± 6M/t², moyenne nodale DKT. Interpolation visuelle entre sommets.'}
        maximum = max(max(face) for face in faces)
    elif solver == 'calculix':
        expected = {f'{e}:{p}' for e in range(1,len(triangles)+1) for p in range(1,10)}
        if set(values) != expected or stress['components'] != ['sxx','syy','szz','sxy','sxz','syz']:
            raise InputError('Points de Gauss S6 incomplets ou convention inconnue')
        raw = [values[f'{e}:{p}'] for e in range(1,len(triangles)+1) for p in range(1,10)]
        envelope = von_mises(raw).reshape(-1,9).max(axis=1).tolist()
        stress_data = {'location':'element_envelope', 'element_MPa':envelope,
                      'display_method':'Enveloppe S6 : maximum de von Mises aux 9 points de Gauss par élément, dans l’épaisseur. Même couleur sur les deux faces ; aucune extrapolation ni moyenne entre éléments.'}
        maximum = max(envelope)
    else:
        raise InputError('Solveur inconnu pour la vue 3D')
    return {'positions_mm':nodes.tolist(), 'triangles':indices,
            'displacements_mm':displacements.tolist(),
            'stress':{**stress_data, 'max_MPa':maximum, 'units':'MPa', 'source_method':stress['method']}}


def result_payload(folder):
    """Load a single, completed run with the exact files recorded in its manifest."""
    run = verified_json(folder, 'run.json')
    if run['execution_status'] != 'completed' or not run.get('results'):
        raise InputError('Calcul incomplet : aucune carte de contraintes disponible')
    tracked = read_json(folder/'manifest.json')['files']
    paths = [run['artifacts'].get(k) for k in ('mesh','fields')]
    if any(not p or p not in tracked for p in paths):
        raise InputError('Maillage ou champ absent du manifeste')
    mesh,fields = [read_json(projects.local_file(folder,p)) for p in paths]
    case = run['case']
    t = case['thickness_mm']
    mass = run['results']['mass_kg']
    if not math.isfinite(t) or t <= 0 or not math.isfinite(mass) or mass <= 0:
        raise InputError('Épaisseur ou masse invalide')
    payload = mesh_payload(mesh,fields,run['solver'],t)
    if not math.isclose(payload['stress']['max_MPa'],run['results']['max_von_mises_MPa'],rel_tol=1e-8,abs_tol=1e-10):
        raise InputError('Le maximum de contraintes 3D diffère du rapport')
    context = {'status':'unavailable', 'reason':'Appuis et charges détaillés absents du manifeste historique.'}
    if 'decks/loads.json' in tracked:
        from .view_loads import load_context
        context = load_context(case, mesh, read_json(projects.local_file(folder, 'decks/loads.json')), run['solver'], mass)
    from .mechanical_limits import assess_limits
    displacement=vectors(list(fields['displacements_mm'].values()),3)
    max_tag = max(fields['displacements_mm'], key=lambda tag: abs(fields['displacements_mm'][tag][2]))
    peak = {'signed_mm': fields['displacements_mm'][max_tag][2], 'position_mm': fields['nodes_mm'][max_tag],
            'displacement_mm': fields['displacements_mm'][max_tag]}
    assessment=assess_limits(case.get('material',{}),case['loads'],t,payload['stress']['max_MPa'],float(np.max(np.abs(displacement[:,2]))))
    return {**payload, 'kind':'result', 'width_mm':case['width_mm'], 'height_mm':case['height_mm'],
            'peak_normal':peak, 'model_assessment':assessment, 'load_context':context,
            'thickness_mm':t, 'mass_kg':mass, 'weight_N':mass*STANDARD_GRAVITY,
            'weight_reference_m_s2':STANDARD_GRAVITY,
            'self_weight_force_N':[mass*g for g in case['loads']['gravity_m_s2']],
            'solver':run['solver'], 'numerical_status':run['numerical_status'],
            'qualification_status':run['qualification_status'], 'physical_sha256':run['physical_sha256'],
            'max_displacement_mm':run['results']['max_displacement_mm']}


def project_view(root, panel, run_id=None):
    root,project = projects.load(root)
    if type(panel) is not int or panel < 1:
        raise InputError('Panneau invalide')
    if run_id:
        records = [r for r in project['history'] if r['id']==run_id and r['panel']==panel]
        if len(records) != 1:
            raise InputError('Calcul absent de ce panneau')
        record = records[0]
        folder = projects.local_file(root,record['directory'])/'result'
        level = None
        study_status = None
        if record['study']:
            study = verified_json(folder,'study.json')
            if study['execution_status'] != 'completed' or not study['runs']:
                raise InputError('Étude inachevée : sélectionner un autre calcul explicitement')
            last = study['runs'][-1]
            if last['execution_status'] != 'completed':
                raise InputError('Dernier niveau de maillage incomplet')
            level = len(study['runs'])
            study_status = study['numerical_status']
            folder = projects.local_file(folder,last['directory'])
            projects.assert_result_binding(root, project, record, study, verified_json(folder, 'run.json'))
        else:
            projects.assert_result_binding(root, project, record, verified_json(folder, 'run.json'))
        payload = result_payload(folder)
        config = digest({'settings':project['settings'],'mechanical':project['mechanical']})
        return {'schema_version':1, **payload, 'panel':panel, 'run_id':run_id, 'revision_id':record['revision'],
                'current':not project['dirty'] and record['revision']==project['active_revision'] and record['configuration_sha256']==config,
                'study_level':level, 'numerical_status':study_status or payload['numerical_status']}
    revisions = [r for r in project['revisions'] if r['id']==project['active_revision']]
    if len(revisions)!=1:
        raise InputError('Analyser la géométrie avant de l’afficher en 3D')
    revision = revisions[0]
    folder = projects.local_file(root,revision['directory'])
    if file_digest(folder/'report.json') != revision['report_sha256']:
        raise InputError('Rapport géométrique modifié')
    report = read_json(folder/'report.json')
    relative = f'panel-{panel:02d}.wkt'
    source = projects.local_file(folder,relative)
    if relative not in report['artifacts'] or file_digest(source)!=report['artifacts'][relative]:
        raise InputError('Géométrie du panneau absente ou modifiée')
    g = wkt.loads(source.read_text())
    s = revision['settings']
    height = s['panel_height_mm']
    if g.is_empty or not g.is_valid or g.geom_type not in ('Polygon','MultiPolygon'):
        raise InputError('Géométrie 3D invalide')
    polygons = [g] if g.geom_type=='Polygon' else list(g.geoms)
    def ring(r):return [[float(x),float(height-y)] for x,y in r.coords]
    def rings(p):return {'outer':ring(p.exterior),'holes':[ring(h) for h in p.interiors]}
    mass = g.area*s['thickness_mm']*s['density_kg_m3']*1e-9
    pieces, xs, ys = tile_polygons(g)
    return {'schema_version':1, 'kind':'geometry', 'panel':panel, 'revision_id':revision['id'], 'current':not project['dirty'],
            'width_mm':s['panel_width_mm'], 'height_mm':height, 'thickness_mm':s['thickness_mm'],
            'mass_kg':mass, 'weight_N':mass*STANDARD_GRAVITY, 'weight_reference_m_s2':STANDARD_GRAVITY,
            'polygons':[rings(p) for p in polygons],
            # Optional: the same surface cut along the grid lines, for the faces only;
            # the walls still follow `polygons`, so no wall stands at a tile joint.
            'tiles':{'size_mm':TILE_MM, 'x_mm':[float(x) for x in xs], 'y_mm':[float(height-y) for y in ys[::-1]],
                     'polygons':[rings(p) for p in pieces]}}
