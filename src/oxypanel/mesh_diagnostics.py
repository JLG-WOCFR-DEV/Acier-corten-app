"""Bounded spatial evidence for refused triangles; no geometry repair."""
import html
import numpy as np
import shapely


def triangle_defects(points, triangles, angles, signed_area, outside, limit=100):
    finite = np.isfinite(angles).all(axis=1)
    minimum = np.where(finite, np.min(angles, axis=1), -1.)
    invalid = (signed_area <= 0) | ~finite
    bad = np.flatnonzero(invalid | (minimum <= 1) | outside)
    ordered = sorted(bad, key=lambda i: (not bool(invalid[i]), minimum[i], int(i)))
    items = []
    for i in ordered[:limit]:
        codes = []
        if invalid[i]:
            codes.append('degenerate_or_inverted')
        if finite[i] and minimum[i] <= 1:
            codes.append('angle_at_or_below_one_degree')
        if outside[i]:
            codes.append('centroid_outside_metal')
        items.append({'triangle_index':int(i), 'node_ids':[int(n) for n in triangles[i]], 'codes':codes,
                      'minimum_angle_deg':float(minimum[i]) if finite[i] else None,
                      'vertices_mm':points[i].tolist(), 'centroid_mm':points[i].mean(axis=0).tolist()})
    return {'schema_version':1, 'coordinates':'mechanical_y_up', 'count':len(bad),
            'limit':limit, 'truncated':len(bad)>limit, 'items':items}


def write_defect_report(path, geometry, defects):
    rings=[geometry.exterior,*geometry.interiors]
    outline=' '.join('M '+' L '.join(f'{x:.12g},{y:.12g}' for x,y in ring.coords)+' Z' for ring in rings)
    def view(bounds, items, markers=False):
        x0,y0,x1,y1=bounds
        w=max(x1-x0,1)
        h=max(y1-y0,1)
        shapes=[]
        for item in items:
            pts=' '.join(f'{x:.12g},{y:.12g}' for x,y in item['vertices_mm'])
            shapes.append(f'<polygon points="{pts}" class="defect"/>')
            if markers:
                x,y=item['centroid_mm']
                shapes.append(f'<circle cx="{x:.12g}" cy="{y:.12g}" r="8" class="marker"/>')
        return f'<svg viewBox="{x0:.12g} {-y1:.12g} {w:.12g} {h:.12g}" role="img" aria-label="Contours métalliques et triangles refusés"><g transform="scale(1,-1)"><use href="#metal"/>{"".join(shapes)}</g></svg>'
    items=defects['items']
    panels=[]
    for item in items:
        pts=np.array(item['vertices_mm'])
        lo=pts.min(axis=0)
        hi=pts.max(axis=0)
        pad=max(float((hi-lo).max())*.3,2.)
        angle=item['minimum_angle_deg']
        label='non fini' if angle is None else f'{angle:.6g}°'
        labels={'angle_at_or_below_one_degree':'Angle inférieur ou égal à 1°',
                'degenerate_or_inverted':'Triangle dégénéré ou inversé',
                'centroid_outside_metal':'Centre du triangle hors du métal'}
        x,y=item['centroid_mm']
        codes=', '.join(labels.get(code,code) for code in item['codes'])
        shortest=float(np.linalg.norm(np.roll(pts,-1,axis=0)-pts,axis=1).min())
        panels.append(f'<details><summary>Triangle {item["triangle_index"]+1} · {label} · X {x:.3f}, Y {y:.3f} mm</summary>'
                      +view((lo[0]-pad,lo[1]-pad,hi[0]+pad,hi[1]+pad),[item])
                      +f'<p>{html.escape(codes)} · Arête la plus courte : {shortest:.6g} mm.</p><p>Nœuds : {html.escape(str(item["node_ids"]))}</p></details>')
    path.write_text(f'''<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Maillage — zones refusées</title>
<style>body{{font:16px system-ui;max-width:1200px;margin:32px auto;padding:0 24px;color:#303936;background:#faf9f6}}.layout{{display:grid;grid-template-columns:minmax(230px,1fr) 2fr;gap:32px}}svg{{display:block;width:100%;max-height:65vh}}#metal{{fill:#e8dbcc;fill-rule:evenodd;stroke:#777;stroke-width:.6;vector-effect:non-scaling-stroke}}.defect{{fill:#c43d2c;fill-opacity:.45;stroke:#a32318;stroke-width:1.5;vector-effect:non-scaling-stroke}}.marker{{fill:none;stroke:#a32318;stroke-width:1.3;vector-effect:non-scaling-stroke}}details{{border-bottom:1px solid #ccc;padding:12px 0}}summary{{cursor:pointer}}details svg{{height:300px;margin-top:12px}}@media(max-width:720px){{.layout{{grid-template-columns:1fr}}}}</style>
<h1>Localiser les triangles refusés</h1><p>{defects['count']} triangles signalés ; {len(items)} affichés, limite {defects['limit']}. Repère mécanique : X vers la droite, Y vers le haut, unités mm.</p>
<p>Les cercles repèrent les zones ; les surfaces rouges sont les triangles. Ouvrez une ligne pour examiner le contour à proximité. Numérotation : rang dans mesh.json, à partir de 1.</p>
<p>Diagnostic géométrique uniquement. Aucun calcul mécanique ni modification du dessin. Une erreur globale de couverture peut ne pas avoir de triangle localisé ici.</p>
<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs><path id="metal" d="{outline}"/></defs></svg>
<div class="layout"><div>{view(geometry.bounds,items,True)}</div><div>{''.join(panels) if items else '<p>Aucun défaut local de ce type.</p>'}</div></div></html>''')


def check_triangles(nodes, triangles, geometry):
    """Vectorized checks preserve the previous coverage and angle thresholds."""
    if not triangles:
        raise ValueError('Maillage vide')
    points = np.array([[nodes[n][:2] for n in tri] for tri in triangles])
    edges = np.roll(points, -1, axis=1) - points
    lengths = np.linalg.norm(edges, axis=2)
    signed_area = (edges[:, 0, 0] * -edges[:, 2, 1] - edges[:, 0, 1] * -edges[:, 2, 0]) / 2
    with np.errstate(divide='ignore', invalid='ignore'):
        angles = np.degrees(np.arccos(np.clip((lengths**2 + np.roll(lengths, -1, axis=1)**2 - np.roll(lengths, -2, axis=1)**2) /
            (2 * lengths * np.roll(lengths, -1, axis=1)), -1, 1)))
    degenerate = int(np.count_nonzero((signed_area <= 0) | ~np.isfinite(angles).all(axis=1)))
    minimum = float(np.nanmin(angles)) if np.isfinite(angles).any() else 0.
    mesh_area = float(np.abs(signed_area).sum())
    polys = shapely.polygons(points)
    shapely.prepare(geometry)
    covered = shapely.covers(geometry, polys)
    outside = float(shapely.area(shapely.difference(polys[~covered], geometry)).sum())
    outside_centroids = ~shapely.covers(geometry, shapely.centroid(polys))
    centroids_outside = int(np.count_nonzero(outside_centroids))
    shape = np.divide(4 * np.sqrt(3) * np.abs(signed_area), (lengths**2).sum(axis=1), out=np.zeros(len(triangles)), where=(lengths**2).sum(axis=1)>0)
    relative = abs(mesh_area - geometry.area) / geometry.area
    return {'mesh_area_mm2': mesh_area, 'geometry_area_mm2': geometry.area, 'relative_area_error': relative,
        'area_outside_metal_mm2': outside, 'centroids_outside_metal': centroids_outside,
        'minimum_angle_deg': minimum, 'degenerate_or_inverted': degenerate,
        'triangle_defects': triangle_defects(points, triangles, angles, signed_area, outside_centroids),
        'shape_quality_percentiles': dict(zip(('min', 'p05', 'median'), np.quantile(shape, [0, .05, .5]).tolist())),
        'passed_basic_checks': bool(relative < 1e-7 and outside < max(1e-6, geometry.area*1e-9) and not centroids_outside and not degenerate and minimum > 1)}
