"""Bounded geometric proposals. Applying a proposal is a separate explicit action."""
from pathlib import Path
import uuid
from shapely import wkt, affinity
from shapely.geometry import Point, LineString, Polygon, box
from shapely.ops import unary_union, nearest_points
from . import projects
from .geometry import polygons
from .model import InputError
from .mechanical_case import number, read_json, write_json, file_digest, strict
from .model import Settings
from .svg import write_svg
from .cutting_workflow import analyze_project_geometry


def position(value,settings):
    if not isinstance(value,(list,tuple)) or len(value)!=2:
        raise InputError('Position X,Y requise')
    return [number(value[0],'X',0,settings.panel_width_mm),number(value[1],'Y',0,settings.panel_height_mm)]


def transform_panel(geometry, settings, operation, parameters):
    """Change one panel in its own plane. Plate thickness is not an input."""
    bounds=box(0,0,settings.panel_width_mm,settings.panel_height_mm)
    if operation=='bridge_group':
        bridges=parameters.get('bridges')
        if not isinstance(bridges,list) or not 1<=len(bridges)<=64:
            raise InputError('Une proposition groupée contient de 1 à 64 ponts.')
        changed=geometry
        for bridge in bridges:
            if not isinstance(bridge,dict) or set(bridge)!={'start','end','width_mm'}:
                raise InputError('Paramètres de pont groupé incomplets ou inconnus.')
            next_geometry=transform_panel(changed,settings,'bridge',bridge)
            if len(polygons(next_geometry))>=len(polygons(changed)):
                raise InputError('Chaque pont du groupe doit relier des pièces distinctes.')
            changed=next_geometry
    elif operation=='simplify_contours':
        tolerance=number(parameters.get('tolerance_mm'),'tolérance de simplification',.001,.15)
        changed=geometry.simplify(tolerance,preserve_topology=True)
        # GEOS may exceed its own tolerance depending on where a contour starts (see contour_detail.py).
        if geometry.boundary.hausdorff_distance(changed.boundary)>tolerance+1e-9:
            changed=geometry.simplify(tolerance/2,preserve_topology=True)
        def topology(g):
            return sorted(len(p.interiors) for p in polygons(g))
        if topology(changed)!=topology(geometry):
            raise InputError('La simplification modifierait les régions ou évidements')
        if any(abs(a-b)>1e-9 for a,b in zip(changed.bounds,geometry.bounds)):
            raise InputError('La simplification modifierait les dimensions extérieures')
        deviation=geometry.boundary.hausdorff_distance(changed.boundary)
        if not changed.is_valid or deviation>tolerance+1e-9:
            raise InputError('Simplification invalide ou écart de contour excessif')
        if changed.symmetric_difference(geometry).area>geometry.area*.001:
            raise InputError('La simplification modifierait plus de 0,1 % de la surface métallique')
    elif operation=='bridge':
        start=position(parameters.get('start'),settings)
        end=position(parameters.get('end'),settings)
        width=number(parameters.get('width_mm'),'largeur de pont',.01,min(settings.panel_width_mm,settings.panel_height_mm)/4)
        if start==end:
            raise InputError('Deux points distincts sont nécessaires')
        patch=LineString([start,end]).buffer(width/2,cap_style='square').intersection(bounds)
        if not patch.intersects(geometry):
            raise InputError('Le pont proposé ne rejoint aucun métal')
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
        if len(candidates)!=1:
            raise InputError('Choisir un point dans un seul évidement fermé')
        changed=geometry.union(candidates[0])
    else:
        raise InputError('Correction non prise en charge')
    if not changed.is_valid or changed.is_empty:
        raise InputError('Proposition géométrique invalide')
    difference=changed.symmetric_difference(geometry).area
    if difference<=1e-8:
        raise InputError('La proposition ne change pas le motif')
    return changed


def change_metrics(before, after):
    def vertices(g):
        return sum(len(r.coords)-1 for p in polygons(g) for r in [p.exterior,*p.interiors])
    return {'boundary_deviation_mm':before.boundary.hausdorff_distance(after.boundary),
            'vertices_before':vertices(before),'vertices_after':vertices(after),
            'difference_fraction_of_metal':before.symmetric_difference(after).area/before.area}


def _geometry_change(root, panel, operation, parameters):
    root,project=projects.load(root)
    revision,folder,report=projects.active(root,project)
    if type(panel) is not int or not 1<=panel<=len(report['panels']):
        raise InputError('Panneau inconnu')
    settings=strict(Settings,project['settings'])
    geometry=wkt.loads((folder/f'panel-{panel:02d}.wkt').read_text())
    changed=transform_panel(geometry, settings, operation, parameters)
    difference=changed.symmetric_difference(geometry).area
    return root, settings, revision, project, changed, difference, geometry


def preview(root, panel, operation, parameters):
    """Transient preview. It does not create a proposal directory."""
    _root, settings, revision, project, changed, difference, geometry = _geometry_change(root, panel, operation, parameters)
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        svg = write_svg(Path(tmp)/'preview.svg', changed, settings.panel_width_mm, settings.panel_height_mm)
    before, after = analyze_project_geometry(_root,geometry,settings), analyze_project_geometry(_root,changed,settings)
    return {'schema_version':1,'purpose':'transient_preview_not_a_revision','base_revision':revision['id'],
            'change_metrics':change_metrics(geometry,changed),
            'panel':panel,'operation':operation,'parameters':parameters,'difference_area_mm2':difference,
            'added_metal_mm2':changed.difference(geometry).area,'removed_metal_mm2':geometry.difference(changed).area,
            'before':before,'after':after,'preview_svg':svg,**difference_layers(geometry,changed,settings),'persisted':False}


def difference_layers(before,after,settings):
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        added=write_svg(Path(tmp)/'added.svg',after.difference(before),settings.panel_width_mm,settings.panel_height_mm)
        removed=write_svg(Path(tmp)/'removed.svg',before.difference(after),settings.panel_width_mm,settings.panel_height_mm)
    return {'added_svg':added,'removed_svg':removed}


def propose(root,panel,operation,parameters):
    with projects.project_writer(root):
        return _propose(root, panel, operation, parameters)


def _bridge_parameters(geometry, settings, center, width_mm):
    # Match analyze()'s stable choice of the main piece, including equal areas.
    pieces = sorted(polygons(geometry), key=lambda p: p.area)
    if len(pieces) < 2:
        raise InputError('Aucun îlot détaché à relier sur ce panneau.')
    island = pieces[0]
    if center is not None:
        point = Point(position(center, settings))
        matches = [p for p in pieces[:-1] if p.covers(point)]
        if len(matches) != 1:
            raise InputError('Choisissez un point dans un îlot détaché, hors de la pièce principale.')
        island = matches[0]
    width = number(settings.ligament_alert_mm if width_mm is None else width_mm,
                   'largeur de pont', .01, min(settings.panel_width_mm, settings.panel_height_mm)/4)
    inner_island = island.buffer(-width/2)
    if inner_island.is_empty:
        raise InputError('Une des pièces est trop étroite pour ancrer ce pont ; épaississez le métal ou préparez une correction manuelle.')
    # Prefer the nearest piece which can actually receive a full-width anchor.
    candidates = [(p, p.buffer(-width/2)) for p in pieces if p is not island]
    candidates = [(p, inset) for p, inset in candidates if not inset.is_empty]
    if not candidates:
        raise InputError('Une des pièces est trop étroite pour ancrer ce pont ; épaississez le métal ou préparez une correction manuelle.')
    target, inner_target = min(candidates, key=lambda row: (island.distance(row[0]), -row[0].area, row[0].bounds))
    # Boundary endpoints at a corner can leave a half-width neck: embed both ends.
    start, end = nearest_points(inner_island, inner_target)
    parameters = {'start': list(start.coords[0]), 'end': list(end.coords[0]), 'width_mm': width}
    changed = transform_panel(geometry, settings, 'bridge', parameters)
    if len(polygons(changed)) >= len(pieces):
        raise InputError('Le pont proposé ne relie pas les pièces ; placez ses extrémités manuellement.')
    return parameters, changed


def suggest_bridge(root, panel, *, center=None, width_mm=None, expected_revision=None, all_islands=False):
    """Prepare, but never apply, one bridge or a bounded group of bridges."""
    with projects.project_writer(root):
        root, project = projects.load(root)
        revision, folder, report = projects.active(root, project)
        if expected_revision is not None and expected_revision != revision['id']:
            raise InputError('Le dessin a changé : actualisez les observations avant de proposer un pont.')
        if type(panel) is not int or not 1 <= panel <= len(report['panels']):
            raise InputError('Panneau inconnu')
        settings = strict(Settings, project['settings'])
        geometry = wkt.loads((folder/f'panel-{panel:02d}.wkt').read_text())
        if type(all_islands) is not bool:
            raise InputError('all_islands : booléen requis.')
        if not all_islands:
            parameters, _ = _bridge_parameters(geometry, settings, center, width_mm)
            return _propose(root, panel, 'bridge', parameters)
        if center is not None:
            raise InputError('Un groupe de ponts vise tous les îlots, sans point de sélection.')
        count = len(polygons(geometry))
        if count < 2:
            raise InputError('Aucun îlot détaché à relier sur ce panneau.')
        if count > 65:
            raise InputError('Plus de 64 îlots : simplifiez le motif ou corrigez-le par étapes.')
        bridges = []
        while len(polygons(geometry)) > 1:
            parameters, geometry = _bridge_parameters(geometry, settings, None, width_mm)
            bridges.append(parameters)
        # A failure above leaves no partial proposal, source change or revision.
        return _propose(root, panel, 'bridge_group', {'bridges': bridges})


def _propose(root,panel,operation,parameters):
    root, settings, revision, project, changed, difference, geometry = _geometry_change(root, panel, operation, parameters)
    from .review_journal import _safe
    identifier='proposal-'+uuid.uuid4().hex[:12]
    dest=_safe(root,'proposals/'+identifier)
    dest.mkdir(parents=True)
    (dest/'geometry.wkt').write_text(changed.wkt)
    write_svg(dest/'preview.svg',changed,settings.panel_width_mm,settings.panel_height_mm)
    data={'schema_version':1,'id':identifier,'base_revision':revision['id'],'base_source_sha256':project['source']['sha256'],
          'change_metrics':change_metrics(geometry,changed),
          'panel':panel,'operation':operation,'parameters':parameters,'difference_area_mm2':difference,
          'added_metal_mm2':changed.difference(geometry).area,'removed_metal_mm2':geometry.difference(changed).area,
          'before':analyze_project_geometry(root,geometry,settings),'after':analyze_project_geometry(root,changed,settings),'geometry_sha256':file_digest(dest/'geometry.wkt'),
          'purpose':'proposal_only_not_applied'}
    write_json(dest/'proposal.json',data)
    return {**data,'preview_svg':(dest/'preview.svg').read_text(),**difference_layers(geometry,changed,settings)}


def apply(root,identifier):
    with projects.project_writer(root):
        return _apply(root, identifier)


def _apply(root,identifier):
    root,project=projects.load(root)
    revision,folder,report=projects.active(root,project)
    if not isinstance(identifier,str) or not identifier.startswith('proposal-') or not identifier[9:].isalnum():
        raise InputError('Identifiant de proposition invalide')
    from .review_journal import _safe
    _safe(root,'proposals/'+identifier)
    data=read_json(_safe(root,'proposals/'+identifier+'/proposal.json'))
    if data['base_revision']!=revision['id'] or data['base_source_sha256']!=project['source']['sha256']:
        raise InputError('Proposition obsolète : la version du dessin a changé')
    proposed_geometry=_safe(root,'proposals/'+identifier+'/geometry.wkt')
    if file_digest(proposed_geometry)!=data['geometry_sha256']:
        raise InputError('Proposition modifiée')
    settings=strict(Settings,project['settings'])
    pieces=[]
    for index in range(1,settings.panels+1):
        geometry=wkt.loads((proposed_geometry if index==data['panel'] else folder/f'panel-{index:02d}.wkt').read_text())
        pieces.append(affinity.translate(geometry,xoff=(index-1)*(settings.panel_width_mm+settings.gap_mm)))
    combined=unary_union(pieces)
    source=_safe(root,'sources/'+identifier+'.svg')
    write_svg(source,combined,settings.width_mm,settings.panel_height_mm)
    versions=project.setdefault('source_versions',[project['source']])
    cursor=project.get('source_cursor',len(versions)-1)
    project['source_versions']=versions[:cursor+1]+[{'path':str(source.relative_to(root)),'original_name':project['source']['original_name'],
          'sha256':file_digest(source),'correction':identifier}]
    project['source_cursor']=len(project['source_versions'])-1
    project['source']=project['source_versions'][-1]
    # Original raster settings must not be re-applied to the generated vector source.
    project['dirty']=True
    projects.save(root,project)
    return projects.analyze_project(root)


def history(root,direction):
    with projects.project_writer(root):
        return _history(root, direction)


def _history(root,direction):
    root,project=projects.load(root)
    versions=project.get('source_versions',[project['source']])
    cursor=project.get('source_cursor',len(versions)-1)
    if direction not in (-1,1):
        raise InputError('Direction annuler/rétablir invalide')
    from .import_candidates import restore_history
    restored = restore_history(root, project, direction)
    if restored is not None:
        return restored
    target=cursor+direction
    if not 0<=target<len(versions):
        raise InputError('Aucune version dans cette direction')
    version=versions[target]
    if file_digest(projects.local_file(root,version['path']))!=version['sha256']:
        raise InputError('Version source modifiée')
    project.update(source_cursor=target,source=version,dirty=True)
    projects.save(root,project)
    return projects.analyze_project(root)
