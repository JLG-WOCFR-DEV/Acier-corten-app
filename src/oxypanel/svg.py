"""Sous-ensemble SVG volontairement strict : aplats noir/blanc, formes fermées.

Les effets non interprétés sont refusés, jamais ignorés à l'export de coupe.
"""
import math
import re
import numpy as np
from defusedxml import ElementTree as ET
from svgpathtools import parse_path, Line, Arc
from shapely import affinity
from shapely.geometry import Polygon, Point, box, LineString
from .geometry import rings_to_region, polygons
from .model import InputError

NUMBER = r"[-+]?(?:\d*\.\d+|\d+\.?\d*)(?:[eE][-+]?\d+)?"


def numbers(text):
    values = re.findall(NUMBER, text)
    rest = re.sub(NUMBER, "", text)
    if rest.strip(" ,\t\n\r"):
        raise InputError(f"Liste de nombres non reconnue : {text[:100]}")
    result = [float(n) for n in values]
    if not all(math.isfinite(v) for v in result):
        raise InputError("Coordonnée non finie.")
    return result


def transform(text):
    result = np.eye(3)
    rest = re.sub(r"[A-Za-z]+\s*\([^)]*\)", "", text)
    if rest.strip(" ,\t\n\r"):
        raise InputError("Transformation SVG non reconnue.")
    for name, args in re.findall(r"([A-Za-z]+)\s*\(([^)]*)\)", text):
        v = numbers(args)
        m = np.eye(3)
        if name == "translate" and len(v) in (1, 2):
            m[:2,2] = [v[0], v[1] if len(v) == 2 else 0]
        elif name == "scale" and len(v) in (1, 2):
            m[0,0], m[1,1] = v[0], v[-1]
        elif name == "matrix" and len(v) == 6:
            a,b,c,d,e,f = v
            m = np.array([[a,c,e],[b,d,f],[0,0,1.]])
        elif name == "rotate" and len(v) in (1, 3):
            a = math.radians(v[0]); c,s = math.cos(a), math.sin(a)
            m[:2,:2] = [[c,-s],[s,c]]
            if len(v) == 3:
                center = np.array(v[1:]); m[:2,2] = center - m[:2,:2] @ center
        else:
            raise InputError(f"Transformation non prise en charge : {name}")
        result = result @ m
    if abs(np.linalg.det(result[:2,:2])) < 1e-15:
        raise InputError("Transformation dégénérée.")
    return result


def apply(geometry, matrix):
    return affinity.affine_transform(geometry, [matrix[0,0],matrix[0,1],matrix[1,0],matrix[1,1],matrix[0,2],matrix[1,2]])


def flatten(segment, tolerance, depth=0):
    if isinstance(segment, Line):
        return [segment.start, segment.end]
    if isinstance(segment, Arc):
        radius = max(abs(segment.radius.real), abs(segment.radius.imag))
        step = 2*math.acos(max(-1, min(1, 1-tolerance/max(radius, tolerance))))
        count = max(2, math.ceil(abs(math.radians(segment.delta))/max(step, 1e-6)))
        if count > 100000:
            raise InputError("Courbe trop complexe pour cette tolérance.")
        return [segment.point(i/count) for i in range(count+1)]
    control = segment.bpoints()
    chord = LineString([(control[0].real, control[0].imag),(control[-1].real,control[-1].imag)])
    error = max(chord.distance(Point(z.real,z.imag)) for z in control)
    if error <= tolerance:
        return [segment.start, segment.end]
    if depth >= 24:
        raise InputError("Impossible de discrétiser la courbe à la tolérance demandée.")
    left,right = segment.split(0.5)
    return flatten(left,tolerance,depth+1)[:-1]+flatten(right,tolerance,depth+1)


def shape(element, tolerance, fill_rule):
    tag = element.tag.rsplit("}",1)[-1]
    def val(key, default="0"):
        raw = element.get(key,default)
        vals = numbers(raw)
        if len(vals) != 1:
            raise InputError(f"Attribut SVG invalide : {key}")
        return vals[0]
    if tag == "rect":
        if val("rx") or val("ry"):
            raise InputError("Convertir les rectangles arrondis en chemins avant import.")
        x,y,w,h = val("x"),val("y"),val("width"),val("height")
        if w <= 0 or h <= 0:
            raise InputError("Rectangle de taille nulle ou négative.")
        return box(x,y,x+w,y+h)
    if tag in ("circle", "ellipse"):
        rx = val("r") if tag == "circle" else val("rx")
        ry = rx if tag == "circle" else val("ry")
        if min(rx,ry) <= 0:
            raise InputError("Rayon non positif.")
        radius = max(rx,ry)
        n = max(16, math.ceil(math.pi/math.acos(max(-1,1-min(tolerance/radius,1)))))
        if n > 100000:
            raise InputError("Ellipse trop complexe.")
        return Polygon([(val("cx")+rx*math.cos(2*math.pi*i/n),val("cy")+ry*math.sin(2*math.pi*i/n)) for i in range(n)])
    if tag == "polygon":
        pts = numbers(element.get("points",""))
        if len(pts) < 6 or len(pts)%2:
            raise InputError("Polygone incomplet.")
        ring = list(zip(pts[::2],pts[1::2])); ring.append(ring[0])
        return rings_to_region([ring], fill_rule)
    if tag == "path":
        try:
            p = parse_path(element.get("d",""))
        except Exception as exc:
            raise InputError(f"Chemin SVG invalide : {exc}") from exc
        rings = []
        for sub in p.continuous_subpaths():
            if not sub.isclosed():
                raise InputError("Chemin SVG ouvert : fermeture explicite nécessaire.")
            points = []
            for seg in sub:
                points += flatten(seg, tolerance)[:-1]
            if not points:
                continue
            points.append(points[0])
            rings.append([(z.real,z.imag) for z in points])
        return rings_to_region(rings,fill_rule)
    raise InputError(f"Élément SVG non pris en charge : {tag}")


def svg_viewport(root):
    if root.tag.rsplit("}",1)[-1] != "svg":
        raise InputError("Document non SVG.")
    viewport = numbers(root.get("viewBox", ""))
    if not viewport:
        def dimension(name):
            value = root.get(name, "")
            match = re.fullmatch(f"({NUMBER})(?:px|mm)?",value)
            if not match:
                raise InputError("SVG sans viewBox : dimensions numériques, px ou mm nécessaires.")
            return float(match[1])
        viewport = [0,0,dimension("width"),dimension("height")]
    if len(viewport) != 4 or not all(math.isfinite(v) for v in viewport) or min(viewport[2:]) <= 0:
        raise InputError("viewBox invalide.")
    return viewport


def read_svg(path, width_mm, height_mm, tolerance_mm=0.15):
    from .source_import import uniform_mapping
    root = ET.parse(path).getroot()
    viewport = svg_viewport(root)
    a,b,c,d,e,f = uniform_mapping(viewport,width_mm,height_mm)['matrix']
    base = np.array([[a,c,e],[b,d,f],[0,0,1.]])
    metal = Polygon()
    supported_styles = {"fill","fill-rule","stroke","stroke-width","opacity","fill-opacity","display","visibility"}
    def walk(el, parent, inherited):
        nonlocal metal
        tag = el.tag.rsplit("}",1)[-1]
        if tag in ("title","desc","metadata"):
            return
        if tag in ("defs",):
            if len(el):
                raise InputError("Définitions SVG non prises en charge ; aplatir le document.")
            return
        if tag in ("style","clipPath","mask","filter","image","text","use","symbol","foreignObject","script"):
            raise InputError(f"Élément {tag} à convertir en surfaces avant import.")
        for key in el.attrib:
            if key in ("clip-path","mask","filter","class") or key.startswith("on"):
                raise InputError(f"Attribut {key} non pris en charge.")
        style = dict(inherited)
        for key in supported_styles:
            if key in el.attrib:
                style[key] = el.attrib[key]
        for declaration in el.get("style","").split(";"):
            if declaration.strip():
                key,sep,value = declaration.partition(":")
                key,value = key.strip(),value.strip()
                if not sep or key not in supported_styles:
                    raise InputError(f"Style non pris en charge : {key}")
                style[key] = value
        if style.get("display") == "none" or style.get("visibility") == "hidden":
            return
        for key in ("opacity","fill-opacity"):
            if float(style.get(key,1)) != 1:
                raise InputError("Transparence non prise en charge ; aplatir en noir/blanc.")
        if style.get("stroke","none") != "none":
            raise InputError("Convertir les traits graphiques en surfaces avant import.")
        matrix = parent @ transform(el.get("transform",""))
        if tag in ("svg","g"):
            if tag == "svg" and el is not root:
                raise InputError("SVG imbriqué non pris en charge.")
            for child in el:
                walk(child,matrix,style)
            return
        color = style.get("fill","black").lower().replace(" ","")
        if color == "none":
            return
        if color not in ("black","#000","#000000","rgb(0,0,0)","white","#fff","#ffffff","rgb(255,255,255)"):
            raise InputError(f"Aplat non binaire : {color}. Utiliser noir et blanc.")
        norm = float(np.linalg.norm(matrix[:2,:2],2))
        region = apply(shape(el,tolerance_mm/norm,style.get("fill-rule","nonzero")),matrix)
        if not region.is_valid:
            raise InputError("Surface invalide après transformation.")
        if color in ("white","#fff","#ffffff","rgb(255,255,255)"):
            metal = metal.difference(region)
        else:
            metal = metal.union(region)
    walk(root,base,{})
    envelope = box(0,0,width_mm,height_mm)
    if not metal.is_empty and not envelope.buffer(tolerance_mm).covers(metal):
        raise InputError("Le dessin dépasse le format déclaré ; recadrage explicite nécessaire.")
    # Coordinates are kept in SVG convention (y downward) throughout the worker;
    # DXF exporter reflects y to a conventional physical lower-left origin.
    return metal.intersection(envelope)


def write_svg(path, geometry, width, height, *, units='mm'):
    if units not in ('mm','px'):
        raise InputError('Unité de sortie SVG non prise en charge.')
    paths = []
    for p in polygons(geometry):
        d = []
        for ring in [p.exterior,*p.interiors]:
            pts = list(ring.coords)
            d.append("M " + " L ".join(f"{x:.9f},{y:.9f}" for x,y in pts[:-1]) + " Z")
        paths.append(f'<path fill="black" fill-rule="evenodd" d="{" ".join(d)}"/>')
    text = f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}{units}" height="{height}{units}" viewBox="0 0 {width} {height}">' + "".join(paths) + "</svg>"
    path.write_text(text)
    return text
