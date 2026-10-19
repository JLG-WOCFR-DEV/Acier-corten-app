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
CSS_PX_PER_UNIT = {"px": 1, "mm": 96 / 25.4, "cm": 96 / 2.54, "in": 96, "pt": 96 / 72, "pc": 16}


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
            a = math.radians(v[0])
            c,s = math.cos(a), math.sin(a)
            m[:2,:2] = [[c,-s],[s,c]]
            if len(v) == 3:
                center = np.array(v[1:])
                m[:2,2] = center - m[:2,:2] @ center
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


def rounded_rect(x, y, w, h, rx, ry, tolerance):
    radius = max(rx, ry)
    step = 2*math.acos(max(-1, 1-min(tolerance/radius, 1)))
    count = max(4, math.ceil((math.pi/2)/max(step, 1e-6)))
    if count > 25000:
        raise InputError("Rectangle arrondi trop complexe.")
    points = []
    for cx, cy, start in ((x+w-rx, y+ry, -math.pi/2), (x+w-rx, y+h-ry, 0),
                          (x+rx, y+h-ry, math.pi/2), (x+rx, y+ry, math.pi)):
        for i in range(count+1):
            a = start + (math.pi/2)*i/count
            points.append((cx+rx*math.cos(a), cy+ry*math.sin(a)))
    region = Polygon(points).buffer(0)
    if not region.is_valid or region.area <= 0:
        raise InputError("Rectangle arrondi invalide.")
    return region


def shape(element, tolerance, fill_rule):
    tag = element.tag.rsplit("}",1)[-1]
    def val(key, default="0"):
        raw = element.get(key,default)
        vals = numbers(raw)
        if len(vals) != 1:
            raise InputError(f"Attribut SVG invalide : {key}")
        return vals[0]
    if tag == "rect":
        x,y,w,h = val("x"),val("y"),val("width"),val("height")
        if w <= 0 or h <= 0:
            raise InputError("Rectangle de taille nulle ou négative.")
        # SVG 1.1: a missing radius takes the other one; both are clamped to half the side.
        rx = val("rx") if element.get("rx") is not None else val("ry")
        ry = val("ry") if element.get("ry") is not None else rx
        if rx < 0 or ry < 0:
            raise InputError("Rayon d'arrondi négatif.")
        rx, ry = min(rx, w/2), min(ry, h/2)
        if not rx or not ry:
            return box(x,y,x+w,y+h)
        return rounded_rect(x, y, w, h, rx, ry, tolerance)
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
        ring = list(zip(pts[::2],pts[1::2]))
        ring.append(ring[0])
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
        # Without viewBox, user units are CSS px whatever unit the size uses:
        # width="900mm" spans 3 401.6 user units, as browsers and normalize() read it.
        def dimension(name):
            value = root.get(name, "")
            match = re.fullmatch(rf"\s*({NUMBER})(px|mm|cm|in|pt|pc)?\s*", value)
            if not match:
                raise InputError("SVG sans viewBox : dimensions numériques, px, mm, cm, in, pt ou pc nécessaires.")
            return float(match[1]) * CSS_PX_PER_UNIT[match[2] or "px"]
        viewport = [0,0,dimension("width"),dimension("height")]
    if len(viewport) != 4 or not all(math.isfinite(v) for v in viewport) or min(viewport[2:]) <= 0:
        raise InputError("viewBox invalide.")
    return viewport


SUPPORTED_STYLES = {"fill","fill-rule","stroke","stroke-width","stroke-opacity","opacity","fill-opacity",
                    "display","visibility","color"}
# Stroke cosmetics with no effect once a stroke is absent or ignored as a hairline.
IGNORED_STYLES = {"stroke-miterlimit","stroke-linecap","stroke-linejoin","stroke-dasharray","stroke-dashoffset",
                  "clip-rule","enable-background","isolation"}
FORBIDDEN = {"script","foreignObject","animate","animateTransform","animateMotion","set"}
CLASS_SELECTOR = re.compile(r"\.[A-Za-z_][\w-]*")


def declarations(text, origin):
    result = {}
    for declaration in text.split(";"):
        if declaration.strip():
            key,sep,value = declaration.partition(":")
            key,value = key.strip(),value.strip()
            if not sep or key not in SUPPORTED_STYLES | IGNORED_STYLES:
                raise InputError(f"Style non pris en charge ({origin}) : {key}")
            if key in SUPPORTED_STYLES:
                result[key] = value
    return result


def stylesheet(root):
    """Class rules of embedded <style> elements, as exported by Illustrator or Figma.

    Only plain class selectors are interpreted: any other selector could match
    elements in ways this reader does not reproduce, so it is refused."""
    rules = {}
    for el in root.iter():
        if el.tag.rsplit("}",1)[-1] != "style":
            continue
        if el.get("type", "text/css") != "text/css" or el.get("media"):
            raise InputError("Feuille de style SVG non prise en charge.")
        css = re.sub(r"/\*.*?\*/", "", el.text or "", flags=re.S)
        position = 0
        for match in re.finditer(r"([^{}]*)\{([^{}]*)\}", css):
            if css[position:match.start()].strip():
                raise InputError("Feuille de style SVG illisible.")
            position = match.end()
            selectors = [s.strip() for s in match[1].split(",")]
            if not all(CLASS_SELECTOR.fullmatch(s) for s in selectors):
                raise InputError(f"Sélecteur CSS non pris en charge : {match[1].strip()[:60]}")
            values = declarations(match[2], "feuille de style")
            for selector in selectors:
                rules.setdefault(selector[1:], {}).update(values)
        if css[position:].strip():
            raise InputError("Feuille de style SVG illisible.")
    return rules


def opacity(value):
    match = re.fullmatch(rf"\s*({NUMBER})(%?)\s*", str(value))
    if not match:
        raise InputError(f"Opacité SVG illisible : {value}")
    return float(match[1]) / (100 if match[2] else 1)


def length(value):
    """A stroke width in user units; absolute CSS units convert at 96 px per inch."""
    match = re.fullmatch(rf"\s*({NUMBER})(px|mm|cm|in|pt|pc)?\s*", str(value))
    if not match:
        raise InputError(f"Épaisseur de trait illisible : {value}")
    return float(match[1]) * CSS_PX_PER_UNIT[match[2] or "px"]


def single(value, name):
    found = numbers(value)
    if len(found) != 1:
        raise InputError(f"Attribut SVG invalide : {name}")
    return found[0]


def parse_document(source):
    """The XML root of an SVG file, or a refusal that names the file as unreadable."""
    try:
        return ET.parse(source).getroot()
    except ET.ParseError as exc:
        raise InputError(f"SVG illisible : XML mal formé ({exc}).") from exc


def tone(value, current):
    """'metal', 'void' or None for a neutral fill; chromatic or mid-grey fills are refused.

    Design tools often export a rich black (#1D1D1B, #231F20) or an off-white:
    a neutral colour within 1/8 of black or white keeps its obvious meaning."""
    color = value.lower().replace(" ","")
    if color == "none":
        return None
    if color == "currentcolor":
        color = current.lower().replace(" ","")
    named = {"black": (0,0,0), "white": (255,255,255)}
    if color in named:
        rgb = named[color]
    elif re.fullmatch(r"#[0-9a-f]{3}", color):
        rgb = tuple(int(c*2, 16) for c in color[1:])
    elif re.fullmatch(r"#[0-9a-f]{6}", color):
        rgb = tuple(int(color[i:i+2], 16) for i in (1,3,5))
    elif match := re.fullmatch(r"rgb\((\d{1,3}%?),(\d{1,3}%?),(\d{1,3}%?)\)", color):
        rgb = tuple(round(int(c[:-1])*2.55) if c.endswith("%") else int(c) for c in match.groups())
        if max(rgb) > 255:
            raise InputError(f"Couleur invalide : {value}")
    else:
        raise InputError(f"Aplat non binaire : {value}. Utiliser noir et blanc.")
    if max(rgb) - min(rgb) <= 32:
        if max(rgb) <= 48:
            return "metal"
        if min(rgb) >= 207:
            return "void"
    raise InputError(f"Aplat non binaire : {value}. Utiliser noir et blanc.")


def read_svg(path, width_mm, height_mm, tolerance_mm=0.15):
    from .source_import import uniform_mapping
    root = parse_document(path)
    viewport = svg_viewport(root)
    a,b,c,d,e,f = uniform_mapping(viewport,width_mm,height_mm)['matrix']
    base = np.array([[a,c,e],[b,d,f],[0,0,1.]])
    for el in root.iter():
        if el.tag.rsplit("}",1)[-1] in FORBIDDEN:
            raise InputError(f"Élément {el.tag.rsplit('}',1)[-1]} non pris en charge.")
    classes = stylesheet(root)
    ids = {el.get("id"): el for el in root.iter() if el.get("id")}
    metal = Polygon()
    def walk(el, parent, inherited, using=()):
        nonlocal metal
        tag = el.tag.rsplit("}",1)[-1]
        if el.tag.startswith("{") and not el.tag.startswith("{http://www.w3.org/2000/svg}"):
            # Editor data (Inkscape namedview, Illustrator variables) is never rendered.
            return
        if tag in ("title","desc","metadata","style","defs"):
            # Definitions are drawn only through <use>; unreferenced ones have no effect.
            return
        if tag in ("clipPath","mask","filter","image","text","symbol"):
            raise InputError(f"Élément {tag} à convertir en surfaces avant import.")
        for key in el.attrib:
            if key in ("clip-path","mask","filter") or key.startswith("on"):
                raise InputError(f"Attribut {key} non pris en charge.")
        style = dict(inherited)
        for key in SUPPORTED_STYLES:
            if key in el.attrib:
                style[key] = el.attrib[key]
        for name in el.get("class","").split():
            style.update(classes.get(name, {}))
        style.update(declarations(el.get("style",""), "attribut style"))
        if style.get("display") == "none" or style.get("visibility") == "hidden":
            return
        for key in ("opacity","fill-opacity"):
            if opacity(style.get(key,1)) != 1:
                raise InputError("Transparence non prise en charge ; aplatir en noir/blanc.")
        matrix = parent @ transform(el.get("transform",""))
        norm = float(np.linalg.norm(matrix[:2,:2],2))
        # Strokes are judged on the drawn shapes, where inheritance is resolved.
        if tag not in ("svg","g","use") and style.get("stroke","none") != "none":
            # A hairline outline (common in exports) does not change the cut beyond the tolerance.
            visible = opacity(style.get("stroke-opacity",1)) != 0
            if visible and length(style.get("stroke-width",1)) * norm > tolerance_mm:
                raise InputError("Convertir les traits graphiques en surfaces avant import.")
        if tag == "use":
            target = ids.get((el.get("href") or el.get("{http://www.w3.org/1999/xlink}href") or "").removeprefix("#"))
            if target is None or not (el.get("href") or el.get("{http://www.w3.org/1999/xlink}href","")).startswith("#"):
                raise InputError("Référence <use> introuvable ou externe.")
            if target in using or len(using) >= 16:
                raise InputError("Références <use> circulaires ou trop profondes.")
            offset = np.eye(3)
            offset[:2,2] = [single(el.get("x","0"), "x"), single(el.get("y","0"), "y")]
            if target.tag.rsplit("}",1)[-1] in ("svg","defs"):
                raise InputError("Référence <use> vers un document ou des définitions.")
            # A referenced element ignores its position in <defs> and inherits from the <use>.
            walk(target, matrix @ offset, style, (*using, el, target))
            return
        if tag in ("svg","g"):
            if tag == "svg" and el is not root:
                raise InputError("SVG imbriqué non pris en charge.")
            for child in el:
                walk(child,matrix,style,using)
            return
        kind = tone(style.get("fill","black"), style.get("color","black"))
        if kind is None:
            return
        region = apply(shape(el,tolerance_mm/norm,style.get("fill-rule","nonzero")),matrix)
        if not region.is_valid:
            raise InputError("Surface invalide après transformation.")
        if kind == "void":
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
