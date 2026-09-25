"""Bounded geometric proposals. Applying a proposal is a separate explicit action."""
from pathlib import Path
import uuid
from shapely import wkt, affinity
from shapely.geometry import Point, LineString, Polygon, box
from shapely.ops import unary_union
from . import projects
from .geometry import analyze, polygons
from .model import InputError
from .mechanical_case import number, read_json, write_json, file_digest, strict
from .model import Settings
from .svg import write_svg


def position(value,settings):
    if not isinstance(value,(list,tuple)) or len(value)!=2:raise InputError('Position X,Y requise')
    return [number(value[0],'X',0,settings.panel_width_mm),number(value[1],'Y',0,settings.panel_height_mm)]


def transform_panel(geometry, settings, operation, parameters):
    """Change one panel in its own plane. Plate thickness is not an input."""
    bounds=box(0,0,settings.panel_width_mm,settings.panel_height_mm)
    if operation=='simplify_contours':
        tolerance=number(parameters.get('tolerance_mm'),'tolérance de simplification',.001,.15)
        changed=geometry.simplify(tolerance,preserve_topology=True)
        topology=lambda g:sorted(len(p.interiors) for p in polygons(g))
        if topology(changed)!=topology(geometry):raise InputError('La simplification modifierait les régions ou évidements')
        if any(abs(a-b)>1e-9 for a,b in zip(changed.bounds,geometry.bounds)):
            raise InputError('La simplification modifierait les dimensions extérieures')
        deviation=geometry.boundary.hausdorff_distance(changed.boundary)
        if not changed.is_valid or deviation>tolerance+1e-9:
            raise InputError('Simplification invalide ou écart de contour excessif')
        if changed.symmetric_difference(geometry).area>geometry.area*.001:
            raise InputError('La simplification modifierait plus de 0,1 % de la surface métallique')
    elif operation=='bridge':
        start=position(parameters.get('start'),settings);end=position(parameters.get('end'),settings)
        width=number(parameters.get('width_mm'),'largeur de pont',.01,min(settings.panel_width_mm,settings.panel_height_mm)/4)
        if start==end:raise InputError('Deux points distincts sont nécessaires')
        patch=LineString([start,end]).buffer(width/2,cap_style='square').intersection(bounds)
        if not patch.intersects(geometry):raise InputError('Le pont proposé ne rejoint aucun métal')
        changed=geometry.union(patch)
    elif operation=='thicken':
        center=position(parameters.get('center'),settings)
        radius=number(parameters.get('radius_mm'),'rayon',.01,min(settings.panel_width_mm,settings.panel_height_mm)/4)
        amount=number(parameters.get('amount_mm'),'épaississement dans le plan',.01,radius/2)
        patch=geometry.buffer(amount).intersection(Point(center).buffer(radius)).intersection(bounds)
        changed=geometry.union(patch)
    elif operation=='remove_hole':
        point=Point(position(parameters.get('center'),settings))
        candidates=[Polygon(r) for polygon in ([geometry] if geometry.geom_type=='Polygon' else geometry.geoms) for r in polygon.interiors if Polygon(r).covers(point)]
        if len(candidates)!=1:raise InputError('Choisir un point dans un seul évidement fermé')
        changed=geometry.union(candidates[0])
    else:raise InputError('Correction non prise en charge')
    if not changed.is_valid or changed.is_empty:raise InputError('Proposition géométrique invalide')
    difference=changed.symmetric_difference(geometry).area
    if difference<=1e-8:raise InputError('La proposition ne change pas le motif')
    return changed


def change_metrics(before, after):
    vertices=lambda g:sum(len(r.coords)-1 for p in polygons(g) for r in [p.exterior,*p.interiors])
    return {'boundary_deviation_mm':before.boundary.hausdorff_distance(after.boundary),
            'vertices_before':vertices(before),'vertices_after':vertices(after),
            'difference_fraction_of_metal':before.symmetric_difference(after).area/before.area}


def _geometry_change(root, panel, operation, parameters):
    root,project=projects.load(root);revision,folder,report=projects.active(root,project)
    if type(panel) is not int or not 1<=panel<=len(report['panels']):raise InputError('Panneau inconnu')
    settings=strict(Settings,project['settings']);geometry=wkt.loads((folder/f'panel-{panel:02d}.wkt').read_text())
    changed=transform_panel(geometry, settings, operation, parameters)
    difference=changed.symmetric_difference(geometry).area
    return root, settings, revision, project, changed, difference, geometry


def preview(root, panel, operation, parameters):
    """Transient preview. It does not create a proposal directory."""
    _root, settings, revision, project, changed, difference, geometry = _geometry_change(root, panel, operation, parameters)
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        svg = write_svg(Path(tmp)/'preview.svg', changed, settings.panel_width_mm, settings.panel_height_mm)
    before, after = analyze(geometry, settings), analyze(changed, settings)
    return {'schema_version':1,'purpose':'transient_preview_not_a_revision','base_revision':revision['id'],
            'change_metrics':change_metrics(geometry,changed),
            'panel':panel,'operation':operation,'parameters':parameters,'difference_area_mm2':difference,
            'added_metal_mm2':changed.difference(geometry).area,'removed_metal_mm2':geometry.difference(changed).area,
            'before':before,'after':after,'preview_svg':svg,'persisted':False}


def propose(root,panel,operation,parameters):
    with projects.project_writer(root):
        return _propose(root, panel, operation, parameters)


def _propose(root,panel,operation,parameters):
    root, settings, revision, project, changed, difference, geometry = _geometry_change(root, panel, operation, parameters)
    identifier='proposal-'+uuid.uuid4().hex[:12];dest=root/'proposals'/identifier;dest.mkdir(parents=True)
    (dest/'geometry.wkt').write_text(changed.wkt)
    write_svg(dest/'preview.svg',changed,settings.panel_width_mm,settings.panel_height_mm)
    data={'schema_version':1,'id':identifier,'base_revision':revision['id'],'base_source_sha256':project['source']['sha256'],
          'change_metrics':change_metrics(geometry,changed),
          'panel':panel,'operation':operation,'parameters':parameters,'difference_area_mm2':difference,
          'added_metal_mm2':changed.difference(geometry).area,'removed_metal_mm2':geometry.difference(changed).area,
          'before':analyze(geometry,settings),'after':analyze(changed,settings),'geometry_sha256':file_digest(dest/'geometry.wkt'),
          'purpose':'proposal_only_not_applied'}
    write_json(dest/'proposal.json',data)
    return {**data,'preview_svg':(dest/'preview.svg').read_text()}


def apply(root,identifier):
    with projects.project_writer(root):
        return _apply(root, identifier)


def _apply(root,identifier):
    root,project=projects.load(root);revision,folder,report=projects.active(root,project)
    if not isinstance(identifier,str) or not identifier.startswith('proposal-') or not identifier[9:].isalnum():raise InputError('Identifiant de proposition invalide')
    dest=root/'proposals'/identifier;data=read_json(dest/'proposal.json')
    if data['base_revision']!=revision['id'] or data['base_source_sha256']!=project['source']['sha256']:
        raise InputError('Proposition obsolète : la version du dessin a changé')
    if file_digest(dest/'geometry.wkt')!=data['geometry_sha256']:raise InputError('Proposition modifiée')
    settings=strict(Settings,project['settings']);pieces=[]
    for index in range(1,settings.panels+1):
        geometry=wkt.loads((dest/'geometry.wkt' if index==data['panel'] else folder/f'panel-{index:02d}.wkt').read_text())
        pieces.append(affinity.translate(geometry,xoff=(index-1)*(settings.panel_width_mm+settings.gap_mm)))
    combined=unary_union(pieces);source=root/'sources'/(identifier+'.svg')
    write_svg(source,combined,settings.width_mm,settings.panel_height_mm)
    versions=project.setdefault('source_versions',[project['source']]);cursor=project.get('source_cursor',len(versions)-1)
    project['source_versions']=versions[:cursor+1]+[{'path':str(source.relative_to(root)),'original_name':project['source']['original_name'],
          'sha256':file_digest(source),'correction':identifier}]
    project['source_cursor']=len(project['source_versions'])-1;project['source']=project['source_versions'][-1]
    # Original raster settings must not be re-applied to the generated vector source.
    project['dirty']=True;projects.save(root,project)
    return projects.analyze_project(root)


def history(root,direction):
    with projects.project_writer(root):
        return _history(root, direction)


def _history(root,direction):
    root,project=projects.load(root);versions=project.get('source_versions',[project['source']]);cursor=project.get('source_cursor',len(versions)-1)
    if direction not in (-1,1):raise InputError('Direction annuler/rétablir invalide')
    target=cursor+direction
    if not 0<=target<len(versions):raise InputError('Aucune version dans cette direction')
    version=versions[target]
    if file_digest(projects.local_file(root,version['path']))!=version['sha256']:raise InputError('Version source modifiée')
    project.update(source_cursor=target,source=version,dirty=True);projects.save(root,project)
    return projects.analyze_project(root)
