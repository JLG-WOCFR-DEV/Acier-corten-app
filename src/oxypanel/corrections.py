"""Bounded geometric proposals. Applying a proposal is a separate explicit action."""
from collections import Counter
from pathlib import Path
import shutil
import uuid
from shapely import wkt, affinity
from shapely.geometry import Point, LineString, Polygon, MultiPolygon, box
from shapely.ops import unary_union, nearest_points
from . import projects
from .geometry import polygons
from .model import InputError
from .mechanical_case import number, read_json, write_json, file_digest, strict
from .model import Settings
from .svg import write_svg
from .cutting_workflow import load_project_brief, prepare_project_analysis


def position(value,settings):
    if not isinstance(value,(list,tuple)) or len(value)!=2:
        raise InputError('Position X,Y requise')
    return [number(value[0],'X',0,settings.panel_width_mm),number(value[1],'Y',0,settings.panel_height_mm)]


def _rect(value, settings, label):
    if not isinstance(value, (list, tuple)) or len(value) != 4:
        raise InputError(f'{label} : rectangle [x, y, largeur, hauteur] requis')
    x = number(value[0], f'{label} X', 0, settings.panel_width_mm)
    y = number(value[1], f'{label} Y', 0, settings.panel_height_mm)
    w = number(value[2], f'{label} largeur', 0.1, settings.panel_width_mm)
    h = number(value[3], f'{label} hauteur', 0.1, settings.panel_height_mm)
    if x + w > settings.panel_width_mm + 1e-9 or y + h > settings.panel_height_mm + 1e-9:
        raise InputError(f'{label} doit tenir dans le panneau ({settings.panel_width_mm:g} × {settings.panel_height_mm:g} mm)')
    return [x, y, w, h], box(x, y, x + w, y + h)


MAX_POLYGON_VERTICES = 64


def _polygon_zone(value, settings, label):
    if not isinstance(value, (list, tuple)) or not 3 <= len(value) <= MAX_POLYGON_VERTICES:
        raise InputError(f'{label} : un contour peint exige entre 3 et {MAX_POLYGON_VERTICES} sommets [x, y].')
    pts = []
    for vertex in value:
        if not isinstance(vertex, (list, tuple)) or len(vertex) != 2:
            raise InputError(f'{label} : chaque sommet du contour peint doit être [x, y].')
        x = number(vertex[0], f'{label} X', 0, settings.panel_width_mm)
        y = number(vertex[1], f'{label} Y', 0, settings.panel_height_mm)
        pts.append([x, y])
    poly = Polygon(pts)
    if not poly.is_valid or poly.is_empty or poly.area <= 1e-3:
        raise InputError(f'{label} : contour peint invalide, croisé ou de surface nulle.')
    return pts, poly


def _zone(value, settings, label):
    if isinstance(value, (list, tuple)) and value and isinstance(value[0], (list, tuple)):
        return _polygon_zone(value, settings, label)
    return _rect(value, settings, label)


def _preserved_rects(value, settings):
    if value is None:
        return [], None
    if not isinstance(value, list) or len(value) > 16:
        raise InputError('Zones protégées : liste d’au plus 16 zones (rectangles ou contours peints) requise')
    coords, shapes = [], []
    for item in value:
        zone_coords, zone_shape = _zone(item, settings, 'zone protégée')
        coords.append(zone_coords)
        shapes.append(zone_shape)
    return coords, (unary_union(shapes) if shapes else None)


def check_zone_conflicts(geometry, preserved, reserved_zones):
    """Détecte tout conflit entre « Protéger le dessin » (contour + vides figés) et « Réserver du métal »."""
    if preserved is None or not reserved_zones:
        return
    for zone in reserved_zones:
        x, y, w, h = zone
        overlap = box(x, y, x + w, y + h).intersection(preserved)
        if not overlap.is_empty and overlap.difference(geometry).area > 1e-6:
            raise InputError(
                'Conflit entre « Protéger le dessin » et « Réserver du métal » : une zone protégée '
                'contient du vide dans une réserve métallique.'
            )


_ZONE_REFUSALS = {
    'bridge': 'Le pont traverse une zone de dessin protégée : placez-le ailleurs ou modifiez la zone.',
    'bridge_group': 'Un des ponts traverse une zone de dessin protégée : reliez cet îlot à la main ou modifiez la zone.',
    'thicken': 'L’épaississement modifierait un contour dans une zone de dessin protégée : déplacez-le, réduisez son rayon ou modifiez la zone.',
    'remove_hole': 'L’évidement à supprimer touche une zone de dessin protégée : modifiez la zone pour le supprimer.',
    'simplify_contours': 'La simplification retoucherait un contour dans une zone de dessin protégée : retirez la zone pour simplifier.',
    'retrace': 'Retracer l’image changerait le dessin dans une zone protégée : retirez la zone pour retracer.',
    'apply': 'Cette proposition modifie une zone de dessin protégée : préparez-la de nouveau avec les zones actuelles.',
    'history': 'Cette version du dessin diffère dans une zone protégée : retirez la zone pour y revenir.',
    'recipe': 'La sortie de la recette modifie une zone de dessin protégée : corrigez la recette ou retirez la zone.',
}


def check_preserved(before, after, preserved, command):
    """The one rule of « Protéger le dessin » : inside a zone, metal, voids, contours and connectivity stay as they are.

    Every command that changes the drawing goes through it. Touching the outer edge of a zone changes no 2D interior
    and is allowed; even a zero-area or sub-micron slit inside a zone is caught via topology and contour length.
    """
    if preserved is None:
        return
    changed = after.symmetric_difference(before).intersection(preserved).area > 1e-6
    if not changed:
        before_polys = polygons(before.intersection(preserved))
        after_polys = polygons(after.intersection(preserved))
        if (
            len(before_polys) != len(after_polys)
            or sum(len(p.interiors) for p in before_polys) != sum(len(p.interiors) for p in after_polys)
            or abs(sum(p.length for p in before_polys) - sum(p.length for p in after_polys)) > 1e-3
        ):
            changed = True
    if changed:
        reason = _ZONE_REFUSALS.get(command, 'Cette correction modifierait une zone de dessin protégée.')
        raise InputError(f'{reason} L’original est conservé.')


def _finding_in_zone(item, zone_box):
    pos = item.get('position_mm')
    if isinstance(pos, (list, tuple)) and len(pos) == 2 and zone_box.covers(Point(pos[0], pos[1])):
        return True
    bounds = item.get('cluster_bounds_mm')
    if isinstance(bounds, (list, tuple)) and len(bounds) == 4:
        return box(*bounds).intersects(zone_box)
    return False


def _junction_summary(before, after, zone_box, geometry, changed, preserved):
    before_counts = Counter(f['code'] for f in before['findings'])
    after_counts = Counter(f['code'] for f in after['findings'])
    new_findings = {code: count - before_counts[code] for code, count in after_counts.items() if count > before_counts[code]}
    resolved_findings = {code: count - after_counts[code] for code, count in before_counts.items() if count > after_counts[code]}
    errors_before = sum(1 for f in before['findings'] if f.get('severity') == 'error')
    errors_after = sum(1 for f in after['findings'] if f.get('severity') == 'error')
    target_before = sum(1 for f in before['findings'] if _finding_in_zone(f, zone_box))
    target_after = sum(1 for f in after['findings'] if _finding_in_zone(f, zone_box))
    outside_change = float(changed.difference(geometry).difference(zone_box).area)
    preserved_change = float(changed.symmetric_difference(geometry).intersection(preserved).area) if preserved is not None else 0.0
    return {
        'mass_delta_g': round((after['metrics']['mass_kg'] - before['metrics']['mass_kg']) * 1000.0, 4),
        'cut_length_delta_mm': round(after['metrics']['cut_length_mm'] - before['metrics']['cut_length_mm'], 4),
        'outside_zone_change_mm2': outside_change,
        'preserved_change_mm2': preserved_change,
        'preserved_zones_intact': preserved_change <= 1e-6,
        'target_findings_before': target_before,
        'target_findings_after': target_after,
        'errors_before': errors_before,
        'errors_after': errors_after,
        'new_findings': new_findings,
        'resolved_findings': resolved_findings,
        'aggravates_target': bool(errors_after > errors_before or target_after > target_before),
    }


def transform_panel(geometry, settings, operation, parameters, *, reserved_zones=None):
    """Change one panel in its own plane. Plate thickness is not an input."""
    bounds=box(0,0,settings.panel_width_mm,settings.panel_height_mm)
    if operation=='bridge_group':
        bridges=parameters.get('bridges')
        specks=parameters.get('specks')
        if not isinstance(bridges,list) or not (0 if specks else 1)<=len(bridges)<=64:
            raise InputError('Une proposition groupée contient de 1 à 64 ponts.')
        changed=geometry
        if specks is not None:
            if not isinstance(specks,dict) or set(specks)!={'area_mm2','count'} or specks['area_mm2']!=SPECK_AREA_MM2:
                raise InputError('Miettes à retirer : paramètres incomplets ou inconnus.')
            changed,count=_without_specks(geometry)
            if not count or count!=specks['count']:
                raise InputError('Les miettes détachées ont changé : préparez de nouveau le groupe de ponts.')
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
    elif operation=='reinforce_junction':
        _, zone_box = _rect(parameters.get('zone_mm'), settings, 'zone de renfort')
        fillet_radius = number(parameters.get('fillet_radius_mm', 4.5), 'rayon de congé', 0.5, 25.0)
        fill_raw = parameters.get('fill_mm')
        fill_box = _rect(fill_raw, settings, 'zone de remplissage')[1] if fill_raw is not None else None
        _, preserved = _preserved_rects(parameters.get('preserved_zones'), settings)
        check_zone_conflicts(geometry, preserved, reserved_zones)
        if fill_box is not None:
            new_fill = fill_box.difference(geometry)
            if new_fill.difference(zone_box).area > 1e-6:
                raise InputError('Le remplissage proposé ajoute du métal en dehors de la zone autorisée.')
            if preserved is not None and new_fill.intersection(preserved).area > 1e-6:
                raise InputError(
                    'Conflit entre le renfort demandé et une zone de dessin protégée : '
                    'le remplissage modifierait un contour figé.'
                )
        joined = geometry if fill_box is None else geometry.union(fill_box)
        rounded = joined.buffer(fillet_radius, quad_segs=24).buffer(-fillet_radius, quad_segs=24)
        allowed = zone_box if preserved is None else zone_box.difference(preserved)
        changed = joined.union(rounded.intersection(allowed)).intersection(bounds)
        added = changed.difference(geometry)
        removed = geometry.difference(changed)
        if removed.area > 1e-6:
            raise InputError('Le renfort de raccord ne doit retirer aucun métal existant.')
        if added.difference(zone_box).area > 1e-6:
            raise InputError('Le renfort dépasse la zone autorisée.')
        if preserved is not None and changed.symmetric_difference(geometry).intersection(preserved).area > 1e-6:
            raise InputError('Le renfort modifierait une zone de dessin protégée.')
        if changed.symmetric_difference(geometry).area <= 1e-8:
            # Say why nothing changes instead of the generic refusal (recette 2.4).
            unprotected = joined.union(rounded.intersection(zone_box)).intersection(bounds)
            if preserved is not None and unprotected.symmetric_difference(geometry).area > 1e-8:
                raise InputError(
                    'Les zones protégées couvrent tout le raccord : aucun congé n’est possible sans toucher '
                    'un contour figé. L’original est conservé.'
                )
            raise InputError(
                'Aucun angle rentrant à arrondir dans la zone avec ce rayon : '
                'le raccord est déjà arrondi ou la zone ne le contient pas. L’original est conservé.'
            )
    elif operation=='reinforcement_set':
        from .reinforcement_search import apply_steps, check_change, validate_steps
        if not isinstance(parameters, dict) or set(parameters) - {'steps', 'preserved_zones'}:
            raise InputError('Ensemble de renforts : champs inconnus.')
        steps = validate_steps(parameters.get('steps'), settings)
        _, preserved = _preserved_rects(parameters.get('preserved_zones'), settings)
        check_zone_conflicts(geometry, preserved, reserved_zones)
        changed = apply_steps(geometry, steps, settings, preserved)
        fills = sum(1 for step in steps if step['kind'] == 'fill')
        reason = check_change(geometry, changed, settings, preserved, allowed_fills=fills)
        if reason:
            raise InputError(reason)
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


def _geometry_change(root, panel, operation, parameters, preserved_zones=None, changed=None):
    root,project=projects.load(root)
    revision,folder,report=projects.active(root,project)
    if type(panel) is not int or not 1<=panel<=len(report['panels']):
        raise InputError('Panneau inconnu')
    settings=strict(Settings,project['settings'])
    geometry=wkt.loads((folder/f'panel-{panel:02d}.wkt').read_text())
    brief = load_project_brief(root)
    reserved = brief['spec'].get('protected_zones') if brief else None
    # Zones sent beside the parameters bind every tool, including those whose parameters know nothing of them.
    zones, preserved = _preserved_rects(preserved_zones, settings)
    check_zone_conflicts(geometry, preserved, reserved)
    if changed is None:
        changed=transform_panel(geometry, settings, operation, parameters, reserved_zones=reserved)
    check_preserved(geometry, changed, preserved, operation)
    difference=changed.symmetric_difference(geometry).area
    return root, settings, revision, project, changed, difference, geometry, zones


def _junction_extra(operation, parameters, settings, before, after, geometry, changed):
    if operation != 'reinforce_junction':
        return {}
    _, zone_box = _rect(parameters.get('zone_mm'), settings, 'zone de renfort')
    _, preserved = _preserved_rects(parameters.get('preserved_zones'), settings)
    summary = _junction_summary(before, after, zone_box, geometry, changed, preserved)
    if parameters.get('reject_if_aggravated') is True and summary['aggravates_target']:
        raise InputError('La retouche aggrave le défaut dans la zone ciblée ; l’original est conservé.')
    return {'junction_summary': summary}


def preview(root, panel, operation, parameters, preserved_zones=None):
    """Transient preview. It does not create a proposal directory."""
    _root, settings, revision, project, changed, difference, geometry, zones = _geometry_change(
        root, panel, operation, parameters, preserved_zones)
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        svg = write_svg(Path(tmp)/'preview.svg', changed, settings.panel_width_mm, settings.panel_height_mm)
    prepared = prepare_project_analysis(_root, settings, project=project)
    before, after = prepared.analyze(geometry), prepared.analyze(changed)
    added, removed = metal_change(geometry, changed)
    extra = _junction_extra(operation, parameters, settings, before, after, geometry, changed)
    return {'schema_version':1,'purpose':'transient_preview_not_a_revision','base_revision':revision['id'],
            'change_metrics':change_metrics(geometry,changed),
            'panel':panel,'operation':operation,'parameters':parameters,'difference_area_mm2':difference,
            'added_metal_mm2':added.area,'removed_metal_mm2':removed.area,
            'before':before,'after':after,'preview_svg':svg,**difference_layers(geometry,changed,settings),**extra,
            **({'preserved_zones':zones} if zones else {}),'persisted':False}


# Overlaying two outlines that share their edges leaves slivers of 1e-13 mm². They are arithmetic, not metal.
NEGLIGIBLE_METAL_MM2 = 1e-3


def metal_change(before, after):
    """Metal added and metal removed, without the slivers of the overlay."""
    return tuple(MultiPolygon([p for p in polygons(change) if p.area > NEGLIGIBLE_METAL_MM2])
                 for change in (after.difference(before), before.difference(after)))


def difference_layers(before,after,settings):
    import tempfile
    added, removed = metal_change(before, after)
    with tempfile.TemporaryDirectory() as tmp:
        added_svg=write_svg(Path(tmp)/'added.svg',added,settings.panel_width_mm,settings.panel_height_mm)
        removed_svg=write_svg(Path(tmp)/'removed.svg',removed,settings.panel_width_mm,settings.panel_height_mm)
    return {'added_svg':added_svg,'removed_svg':removed_svg}


def propose(root,panel,operation,parameters,preserved_zones=None):
    with projects.project_writer(root):
        if operation == 'retrace':
            return _propose_retrace(root, panel, preserved_zones)
        return _propose(root, panel, operation, parameters, preserved_zones=preserved_zones)


def _propose_retrace(root, panel, preserved_zones):
    # The drawing comes from the kept image, not from the present geometry: it takes no parameter.
    from . import mask_trace
    root, project = projects.load(root)
    _, folder, _ = projects.active(root, project)
    if panel != 1:
        raise InputError('Panneau inconnu')
    changed, parameters = mask_trace.drawing(root, project, strict(Settings, project['settings']))
    added, removed = metal_change(wkt.loads((folder/'panel-01.wkt').read_text()), changed)
    if added.is_empty and removed.is_empty:
        raise InputError('Le dessin est déjà celui que cette version trace à partir de l’image.')
    return _propose(root, panel, 'retrace', parameters, preserved_zones=preserved_zones, changed=changed,
                    source_after={**project['source'], 'retraced_from': parameters['image_sha256']})


# Un métal détaché plus petit ne reçoit aucun pont et tomberait à la découpe : reste de tracé ou d'arrondi.
SPECK_AREA_MM2 = 1.5


def _without_specks(geometry):
    parts = polygons(geometry)
    main = max(parts, key=lambda p: p.area)
    kept = [p for p in parts if p is main or p.area >= SPECK_AREA_MM2]
    return (geometry, 0) if len(kept) == len(parts) else (unary_union(kept), len(parts) - len(kept))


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
        if island.area < SPECK_AREA_MM2:
            raise InputError('Cet îlot est une miette de moins de 1,5 mm², trop petite pour un pont. '
                             '« Relier tous les îlots » la retire.')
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


def suggest_bridge(root, panel, *, center=None, width_mm=None, expected_revision=None, all_islands=False,
                   preserved_zones=None):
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
            return _propose(root, panel, 'bridge', parameters, preserved_zones=preserved_zones)
        if center is not None:
            raise InputError('Un groupe de ponts vise tous les îlots, sans point de sélection.')
        if len(polygons(geometry)) < 2:
            raise InputError('Aucun îlot détaché à relier sur ce panneau.')
        geometry, specks = _without_specks(geometry)
        count = len(polygons(geometry))
        if count > 65:
            raise InputError('Plus de 64 îlots : simplifiez le motif ou corrigez-le par étapes.')
        bridges = []
        while len(polygons(geometry)) > 1:
            parameters, geometry = _bridge_parameters(geometry, settings, None, width_mm)
            bridges.append(parameters)
        # A failure above leaves no partial proposal, source change or revision.
        return _propose(root, panel, 'bridge_group', {
            'bridges': bridges, **({'specks': {'area_mm2': SPECK_AREA_MM2, 'count': specks}} if specks else {}),
        }, preserved_zones=preserved_zones)


def _propose(root,panel,operation,parameters,*,extra=None,preserved_zones=None,changed=None,source_after=None):
    root, settings, revision, project, changed, difference, geometry, zones = _geometry_change(
        root, panel, operation, parameters, preserved_zones, changed)
    prepared = prepare_project_analysis(root, settings, project=project)
    # Judged as it will be once applied: a contour read from an image is only as fine as its pixels.
    judged = prepared if source_after is None else prepare_project_analysis(
        root, settings, project={**project, 'source': source_after})
    before, after = prepared.analyze(geometry), judged.analyze(changed)
    added, removed = metal_change(geometry, changed)
    extra_fields = extra
    extra = _junction_extra(operation, parameters, settings, before, after, geometry, changed)
    from .review_journal import _safe
    identifier='proposal-'+uuid.uuid4().hex[:12]
    dest=_safe(root,'proposals/'+identifier)
    dest.mkdir(parents=True)
    try:
        (dest/'geometry.wkt').write_text(changed.wkt)
        write_svg(dest/'preview.svg',changed,settings.panel_width_mm,settings.panel_height_mm)
        data={'schema_version':1,'id':identifier,'base_revision':revision['id'],'base_source_sha256':project['source']['sha256'],
              'change_metrics':change_metrics(geometry,changed),
              'panel':panel,'operation':operation,'parameters':parameters,'difference_area_mm2':difference,
              'added_metal_mm2':added.area,'removed_metal_mm2':removed.area,
              'before':before,'after':after,'geometry_sha256':file_digest(dest/'geometry.wkt'),
              **extra,**(extra_fields or {}),**({'preserved_zones':zones} if zones else {}),
              'purpose':'proposal_only_not_applied'}
        write_json(dest/'proposal.json',data)
        return {**data,'preview_svg':(dest/'preview.svg').read_text(),**difference_layers(geometry,changed,settings)}
    except BaseException:
        # Interrupted or refused while writing: a folder without its record would be a phantom proposal.
        shutil.rmtree(dest, ignore_errors=True)
        raise


def propose_junction_variants(
    root,
    panel,
    zone_mm,
    *,
    fill_mm=None,
    radii_mm=(3.0, 4.5, 6.0),
    preserved_zones=None,
    reject_if_aggravated=False,
):
    """Compare plusieurs variantes de congé/renfort sur une même zone en protégeant le dessin."""
    with projects.project_writer(root):
        root, project = projects.load(root)
        revision, folder, report = projects.active(root, project)
        if type(panel) is not int or not 1 <= panel <= len(report['panels']):
            raise InputError('Panneau inconnu')
        settings = strict(Settings, project['settings'])
        zone_coords, _ = _rect(zone_mm, settings, 'zone de renfort')
        if not isinstance(radii_mm, (list, tuple)) or not 1 <= len(radii_mm) <= 4:
            raise InputError('Choisissez entre 1 et 4 rayons de congé à comparer.')
        radii = [number(r, 'rayon de congé', 0.5, 25.0) for r in radii_mm]
        if len(set(radii)) != len(radii):
            raise InputError('Les rayons de congé à comparer doivent être distincts.')
        geometry = wkt.loads((folder / f'panel-{panel:02d}.wkt').read_text())
        original = prepare_project_analysis(root, settings, project=project).analyze(geometry)
        variants = []
        for radius in radii:
            params = {
                'zone_mm': zone_coords,
                'fillet_radius_mm': radius,
                **({'fill_mm': fill_mm} if fill_mm is not None else {}),
                **({'preserved_zones': preserved_zones} if preserved_zones else {}),
                **({'reject_if_aggravated': True} if reject_if_aggravated else {}),
            }
            label = f"Congé R {f'{radius:g}'.replace('.', ',')} mm" + (' + fond relevé' if fill_mm is not None else '')
            try:
                prop = _propose(root, panel, 'reinforce_junction', params)
                variants.append(
                    {'label': label, 'fillet_radius_mm': radius, 'status': 'proposed', 'proposal': prop, 'error': None}
                )
            except InputError as exc:
                variants.append(
                    {'label': label, 'fillet_radius_mm': radius, 'status': 'rejected', 'proposal': None, 'error': str(exc)}
                )
        return {
            'schema_version': 1,
            'purpose': 'junction_variants_comparison',
            'base_revision': revision['id'],
            'panel': panel,
            'zone_mm': zone_coords,
            'original': original,
            'variants': variants,
        }


def apply(root,identifier,preserved_zones=None):
    with projects.project_writer(root):
        return _apply(root, identifier, preserved_zones)


def _apply(root,identifier,preserved_zones=None):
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
    # The zones of the moment of applying, not those of the preparation: one drawn since then still holds.
    _, preserved = _preserved_rects(preserved_zones, settings)
    if preserved is not None:
        base=wkt.loads((folder/f"panel-{data['panel']:02d}.wkt").read_text())
        brief = load_project_brief(root)
        reserved = brief['spec'].get('protected_zones') if brief else None
        check_zone_conflicts(base, preserved, reserved)
        check_preserved(base, wkt.loads(proposed_geometry.read_text()), preserved, 'apply')
    panels=[wkt.loads((proposed_geometry if index==data['panel'] else folder/f'panel-{index:02d}.wkt').read_text())
            for index in range(1,settings.panels+1)]
    archive_meta = {}
    if data.get('operation') == 'ai_retouch' and isinstance(data.get('retouch_archive'), dict):
        archive_meta = {
            'ai_retouch_archive': data['retouch_archive']['archive_path'],
            'ai_retouch_source_sha256': data['retouch_archive']['source_sha256'],
        }
    if data.get('operation') == 'retrace':
        archive_meta = {'retraced_from': data['parameters']['image_sha256']}
    store_drawing(root, project, settings, panels, identifier, archive_meta)
    return projects.analyze_project(root)


def store_drawing(root, project, settings, panels, identifier, archive_meta=None):
    """The corrected panels become the source of the project, one step further in its history."""
    from .review_journal import _safe
    combined=unary_union([affinity.translate(geometry,xoff=index*(settings.panel_width_mm+settings.gap_mm))
                          for index,geometry in enumerate(panels)])
    source=_safe(root,'sources/'+identifier+'.svg')
    write_svg(source,combined,settings.width_mm,settings.panel_height_mm)
    versions=project.setdefault('source_versions',[project['source']])
    cursor=project.get('source_cursor',len(versions)-1)
    project['source_versions']=versions[:cursor+1]+[{'path':str(source.relative_to(root)),'original_name':project['source']['original_name'],
          'sha256':file_digest(source),'correction':identifier,**(archive_meta or {})}]
    project['source_cursor']=len(project['source_versions'])-1
    project['source']=project['source_versions'][-1]
    # Original raster settings must not be re-applied to the generated vector source.
    project['dirty']=True
    projects.save(root,project)


def history(root,direction,*,panel=None,preserved_zones=None):
    with projects.project_writer(root):
        return _history(root, direction, panel, preserved_zones)


def drawing_guard(root, project, panel, preserved_zones):
    """Check for commands which put back a whole drawing: undo, redo, the output of a recipe.

    Returns a function to call with the panel about to replace the current one, before anything is written.
    """
    if not preserved_zones:
        return None
    if project['dirty'] or not project['active_revision']:
        raise InputError('Zones protégées : analysez le dessin actuel avant cette commande, '
                         'sinon elles ne peuvent pas être vérifiées. L’original est conservé.')
    _revision, folder, report = projects.active(root, project)
    if type(panel) is not int or not 1 <= panel <= len(report['panels']):
        raise InputError('Zones protégées : panneau inconnu.')
    _, preserved = _preserved_rects(preserved_zones, strict(Settings, project['settings']))
    before = wkt.loads((folder/f'panel-{panel:02d}.wkt').read_text())
    return lambda after, command: check_preserved(before, after, preserved, command)


def _history_check(root, project, panel, guard, before_settings):
    """Compare the drawing a history step brings back, before it is saved."""
    if guard is None:
        return
    if project['settings'] != before_settings:
        raise InputError('Zones protégées : cette étape change aussi les dimensions du projet, '
                         'elles ne peuvent pas être vérifiées. Retirez-les pour continuer ; l’original est conservé.')
    guard(projects.analysed_panel(root, project, panel), 'history')


def _history(root,direction,panel=None,preserved_zones=None):
    root,project=projects.load(root)
    guard=drawing_guard(root, project, panel, preserved_zones)
    before_settings=project['settings']
    versions=project.get('source_versions',[project['source']])
    cursor=project.get('source_cursor',len(versions)-1)
    if direction not in (-1,1):
        raise InputError('Direction annuler/rétablir invalide')
    from .import_candidates import restore_history
    restored = restore_history(
        root, project, direction, check=lambda changed: _history_check(root, changed, panel, guard, before_settings))
    if restored is not None:
        return restored
    target=cursor+direction
    if not 0<=target<len(versions):
        raise InputError('Aucune version dans cette direction')
    version=versions[target]
    if file_digest(projects.local_file(root,version['path']))!=version['sha256']:
        raise InputError('Version source modifiée')
    from .straighten import step
    ready=step(project,cursor,target)
    project.update(source_cursor=target,source=versions[target],dirty=True)
    _history_check(root, project, panel, guard, before_settings)
    projects.save(root,project)
    # The photograph as imported, never framed: nothing to analyse before it is placed or straightened again.
    return projects.analyze_project(root) if ready else projects.snapshot(root)
