"""Sous-ensemble SVG volontairement strict : aplats noir/blanc, formes fermées.

Les effets non interprétés sont refusés, jamais ignorés à l'export de coupe.
"""
from itertools import islice
import math
import re
import numpy as np
from defusedxml import ElementTree as ET
import shapely
from shapely import STRtree, affinity
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box
from shapely.ops import unary_union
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
    from svgpathtools import Arc, Line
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


def path_points(element, tolerance, *, closed=True):
    # Loads scipy: on use only, every command starts a process and most of them read no path.
    from svgpathtools import parse_path
    try:
        path = parse_path(element.get("d",""))
    except Exception as exc:
        raise InputError(f"Chemin SVG invalide : {exc}") from exc
    if not path:
        raise InputError("Chemin SVG vide.")
    rings = []
    for sub in path.continuous_subpaths():
        if closed and not sub.isclosed():
            raise InputError("Chemin SVG ouvert : fermeture explicite nécessaire.")
        points = []
        for segment in sub:
            points += flatten(segment, tolerance)[:-1]
        if points:
            # A closed ring ends exactly on its first point; an open stroke on its own end.
            points.append(points[0] if closed else sub[-1].end)
            rings.append([(z.real,z.imag) for z in points])
    return rings


def polygon_points(element):
    pts = numbers(element.get("points",""))
    if len(pts) < 6 or len(pts)%2:
        raise InputError("Polygone incomplet.")
    ring = list(zip(pts[::2],pts[1::2]))
    return [*ring, ring[0]]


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
        return rings_to_region([polygon_points(element)], fill_rule)
    if tag == "path":
        return rings_to_region(path_points(element, tolerance),fill_rule)
    raise InputError(f"Élément SVG non pris en charge : {tag}")


def stroke_lines(element, tolerance):
    tag = element.tag.rsplit("}",1)[-1]
    if tag == "path":
        return [LineString(points) for points in path_points(element, tolerance, closed=False)]
    if tag == "polygon":
        return [LineString(polygon_points(element))]
    if tag == "polyline":
        pts = numbers(element.get("points",""))
        if len(pts) < 4 or len(pts)%2:
            raise InputError("Ligne brisée incomplète.")
        return [LineString(zip(pts[::2],pts[1::2]))]
    if tag == "line":
        return [LineString([(single(element.get(x,"0"), x), single(element.get(y,"0"), y))
                            for x,y in (("x1","y1"),("x2","y2"))])]
    return [shape(element, tolerance, "nonzero").boundary]


def miter_tips(line, radius, limit):
    # SVG falls back to a bevel at the limit; GEOS instead clips the miter tip.
    points = []
    for point in line.coords:
        if not points or point != points[-1]:
            points.append(point)
    if len(points) > 2 and points[0] == points[-1]:
        points = [points[-2], *points]
    for start, corner, end in zip(points, points[1:], points[2:]):
        u, v = np.subtract(corner, start), np.subtract(end, corner)
        u, v = u/np.linalg.norm(u), v/np.linalg.norm(v)
        cross, dot = u[0]*v[1]-u[1]*v[0], float(np.dot(u,v))
        if abs(cross) < 1e-12 or 1+dot <= 0:
            continue
        ratio = math.sqrt(2/(1+dot))
        if ratio > limit:
            continue
        side = 1 if cross > 0 else -1
        n1, n2 = side*np.array([u[1],-u[0]]), side*np.array([v[1],-v[0]])
        yield Polygon([corner+radius*n1, corner+radius*(n1+n2)/(1+dot), corner+radius*n2])


def stroke_region(element, style, width, tolerance):
    if element.get("vector-effect","none") != "none":
        raise InputError("Effet vectoriel du trait non pris en charge en mode metal.")
    dash = style.get("stroke-dasharray","none").strip()
    if dash != "none":
        parts = [part for part in re.split(r"[\s,]+", dash) if part]
        if not parts or any((single(part[:-1],"stroke-dasharray") if part.endswith("%") else length(part)) != 0
                            for part in parts):
            raise InputError("Traits pointillés (stroke-dasharray) non pris en charge en mode metal.")
    if opacity(style.get("stroke-opacity",1)) != 1:
        raise InputError("Transparence du trait non prise en charge ; aplatir en noir/blanc.")
    cap = {"butt":"flat", "round":"round", "square":"square"}.get(style.get("stroke-linecap","butt"))
    join = style.get("stroke-linejoin","miter")
    if cap is None or join not in ("miter","round","bevel"):
        raise InputError("Extrémité ou jointure de trait SVG non prise en charge.")
    try:
        limit = float(style.get("stroke-miterlimit",4))
    except ValueError as exc:
        raise InputError("Limite de jointure SVG illisible.") from exc
    if join == "miter" and not 1 <= limit <= 100:
        # Unbounded or invalid numeric limits use round joins to avoid extreme spikes.
        join = "round"
    radius = width/2
    step = math.acos(max(-1, 1-min(tolerance/radius,1)))
    count = max(16, math.ceil(math.pi/(4*max(step,1e-6))))
    if count > 25000:
        raise InputError("Trait trop complexe pour cette tolérance.")
    regions = []
    for line in stroke_lines(element, tolerance):
        regions.append(line.buffer(radius, quad_segs=count, cap_style=cap,
                                   join_style="bevel" if join == "miter" else join))
        if join == "miter":
            regions.extend(miter_tips(line, radius, limit))
    return unary_union(regions)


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
                    "display","visibility","color","stroke-miterlimit","stroke-linecap","stroke-linejoin",
                    "stroke-dasharray"}
IGNORED_STYLES = {"stroke-dashoffset","clip-rule","enable-background","isolation"}
FORBIDDEN = {"script","foreignObject","animate","animateTransform","animateMotion","set"}
CLASS_SELECTOR = re.compile(r"\.[A-Za-z_][\w-]*")
CONTAINERS = {"svg","g","symbol","use"}
UNDRAWN = {"title","desc","metadata","style","defs"}


def declarations(text, origin, strict=True):
    result = {}
    for declaration in text.split(";"):
        if declaration.strip():
            key,sep,value = declaration.partition(":")
            key,value = key.strip(),value.strip()
            if strict and (not sep or key not in SUPPORTED_STYLES | IGNORED_STYLES):
                raise InputError(f"Style non pris en charge ({origin}) : {key}")
            if strict and "!" in value:
                raise InputError(f"Priorité CSS « !important » non prise en charge ({origin}) : {key}")
            if key in SUPPORTED_STYLES:
                result[key] = value
    return result


def stylesheet(root):
    """Class rules of embedded <style> elements, as exported by Illustrator or Figma: {class: {property: (rank, value)}}.

    The rank is the place of the rule in the sheet: between classes of one element, the last rule wins.
    Only plain class selectors are interpreted: any other selector could match
    elements in ways this reader does not reproduce, so it is refused."""
    rules, rank = {}, 0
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
            rank += 1
            values = {key: (rank, value) for key, value in declarations(match[2], "feuille de style").items()}
            for selector in selectors:
                rules.setdefault(selector[1:], {}).update(values)
        if css[position:].strip():
            raise InputError("Feuille de style SVG illisible.")
    return rules


def own_style(el, classes, strict=True):
    """Properties set on the element itself: its attributes, then its classes, then its style attribute."""
    style = {key: el.attrib[key] for key in SUPPORTED_STYLES if key in el.attrib}
    ranked = {}
    for name in el.get("class","").split():
        for key, rule in classes.get(name, {}).items():
            ranked[key] = max(ranked.get(key, rule), rule)
    style.update((key, value) for key, (_, value) in ranked.items())
    style.update(declarations(el.get("style",""), "attribut style", strict))
    return style


def visibility(style, inherited):
    """Whether the element is drawn: unlike display, visibility can be set again inside a hidden group."""
    value = style.get("visibility", "inherit").strip().lower()
    if value in ("inherit","unset"):
        return inherited
    if value in ("visible","initial"):
        return True
    if value in ("hidden","collapse"):
        return False
    raise InputError(f"Visibilité SVG non prise en charge : {value}")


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


def symbol_viewport(symbol, use, parent_size):
    size = []
    for name, parent in zip(("width","height"), parent_size):
        raw = use.get(name, symbol.get(name,"100%"))
        match = re.fullmatch(rf"\s*({NUMBER})%\s*", raw)
        value = float(match[1])*parent/100 if match else length(raw)
        if not math.isfinite(value) or value < 0:
            raise InputError(f"Dimension de symbole invalide : {name}")
        size.append(value)
    mapping = np.eye(3)
    if symbol.get("viewBox") is None or not all(size):
        return mapping, size, size
    viewport = numbers(symbol.get("viewBox"))
    if len(viewport) != 4 or min(viewport[2:]) <= 0:
        raise InputError("viewBox de symbole invalide.")
    x,y,w,h = viewport
    width,height = size
    ratio = symbol.get("preserveAspectRatio","xMidYMid meet").split()
    sx,sy = width/w,height/h
    if ratio == ["none"]:
        if not math.isclose(sx,sy,rel_tol=1e-9):
            raise InputError("Symbole : viewBox et preserveAspectRatio demandent un étirement non uniforme.")
        align,scale = "xMinYMin",sx
    elif (len(ratio) in (1,2) and re.fullmatch(r"x(Min|Mid|Max)Y(Min|Mid|Max)", ratio[0])
          and (len(ratio) == 1 or ratio[1] in ("meet","slice"))):
        align = ratio[0]
        scale = max(sx,sy) if ratio[-1] == "slice" else min(sx,sy)
    else:
        raise InputError("preserveAspectRatio de symbole non pris en charge.")
    if not math.isfinite(scale) or scale <= 0:
        raise InputError("Échelle de symbole non calculable.")
    fx,fy = ({"Min":0,"Mid":.5,"Max":1}[part] for part in (align[1:4],align[5:8]))
    mapping[:2,:2] *= scale
    mapping[:2,2] = [-x*scale+(width-w*scale)*fx, -y*scale+(height-h*scale)*fy]
    return mapping, size, [width/scale,height/scale]


# Longest run of same-colour surfaces still applied one by one.
MERGED_RUN = 256


def _disjoint_surfaces(regions):
    if not all(isinstance(region, (Polygon, MultiPolygon)) and region.area > 0 for region in regions):
        return False
    tree = STRtree(regions)
    # Each region hits itself. Query one at a time so a crossing grid does not
    # allocate all intersecting pairs before we can fall back to painting in order.
    return all(len(tree.query(region, predicate="intersects")) == 1 for region in regions)


def read_svg(path, width_mm, height_mm, tolerance_mm=0.15, strokes="refuse", *, return_report=False):
    """Read binary fills, optionally adding thick strokes as metal regardless of colour.

    Hairlines keep their historical behaviour in every mode. Miter limits outside
    [1, 100] use round joins. With return_report, also return counts of rendered
    stroke/symbol instances (each visible <use> counts separately). Symbols use
    their viewport for clipping; nonuniform preserveAspectRatio="none" is refused.
    """
    from .source_import import uniform_mapping
    if strokes not in ("refuse","metal","ignore"):
        raise InputError("Mode de traits SVG inconnu : choisir refuse, metal ou ignore.")
    root = parse_document(path)
    viewport = svg_viewport(root)
    a,b,c,d,e,f = uniform_mapping(viewport,width_mm,height_mm)['matrix']
    base = np.array([[a,c,e],[b,d,f],[0,0,1.]])
    for el in root.iter():
        if el.tag.rsplit("}",1)[-1] in FORBIDDEN:
            raise InputError(f"Élément {el.tag.rsplit('}',1)[-1]} non pris en charge.")
    classes = stylesheet(root)
    ids = {el.get("id"): el for el in root.iter() if el.get("id")}

    def reference(el):
        return el.get("href") or el.get("{http://www.w3.org/1999/xlink}href") or ""

    def shows(el, seen):
        """Whether an element of a hidden group makes something visible again. What stays hidden is never checked."""
        style = own_style(el, classes, strict=False)
        return style.get("display") != "none" and (visibility(style, False) or shows_below(el, seen))

    def shows_below(el, seen):
        if el.tag.rsplit("}",1)[-1] == "use":
            inside = [ids[key] for key in [reference(el).removeprefix("#")] if key in ids]
        else:
            inside = [child for child in el if child.tag.rsplit("}",1)[-1] not in UNDRAWN | {"symbol"}]
        for child in inside:
            if child not in seen:
                seen.add(child)
                if shows(child, seen):
                    return True
        return False

    report = {"strokes_converted":0, "strokes_ignored":0, "symbols_resolved":0}
    metal = Polygon()
    # Repeated overlays on a growing region are quadratic. Batch long runs of
    # disjoint surfaces and flush at colour changes to preserve the painting order.
    # Keep short, touching, overlapping or mixed-dimension runs in overlay order.
    painted = []
    painted_kind = None
    empty_overlays = []

    def in_paint_order():
        regions = iter(painted)
        start = 0
        for stop, empty in empty_overlays:
            yield from islice(regions, stop - start)
            yield empty
            start = stop
        yield from regions

    def flush_paint():
        nonlocal metal
        if len(painted) > MERGED_RUN and _disjoint_surfaces(painted):
            if painted_kind == "metal":
                metal = unary_union([metal, *painted])
            else:
                metal = metal.difference(unary_union(painted))
        else:
            for region in in_paint_order():
                metal = metal.union(region) if painted_kind == "metal" else metal.difference(region)
        painted.clear()
        empty_overlays.clear()

    def paint(region, kind):
        nonlocal painted_kind
        if kind != painted_kind:
            flush_paint()
            painted_kind = kind
        if region.is_empty:
            # Empty overlays can rotate rings in GEOS. Replay them only on the
            # sequential path to preserve its WKT, without counting them in the run.
            empty_overlays.append((len(painted), region))
        else:
            painted.append(region)

    def walk(el, parent, inherited, using=(), viewport_size=viewport[2:], clip=None, symbol_use=None, shown=True):
        tag = el.tag.rsplit("}",1)[-1]
        if el.tag.startswith("{") and not el.tag.startswith("{http://www.w3.org/2000/svg}"):
            # Editor data (Inkscape namedview, Illustrator variables) is never rendered.
            return
        if tag in UNDRAWN or (tag == "symbol" and symbol_use is None):
            # Definitions are drawn only through <use>; unreferenced ones have no effect.
            return
        if not shown and not shows(el, set()):
            return
        if tag in ("clipPath","mask","filter","image","text"):
            raise InputError(f"Élément {tag} à convertir en surfaces avant import.")
        for key in el.attrib:
            if key in ("clip-path","mask","filter") or key.startswith("on"):
                raise InputError(f"Attribut {key} non pris en charge.")
        own = own_style(el, classes)
        style = {**inherited, **own}
        shown = visibility(own, shown)
        if style.get("display") == "none" or not shown and not (tag in CONTAINERS and shows_below(el, set())):
            return
        for key in ("opacity","fill-opacity"):
            if opacity(style.get(key,1)) != 1:
                raise InputError("Transparence non prise en charge ; aplatir en noir/blanc.")
        matrix = parent @ transform(el.get("transform",""))
        if tag == "symbol":
            mapping, size, viewport_size = symbol_viewport(el, symbol_use, viewport_size)
            if not all(size):
                return
            boundary = apply(box(0,0,*size),matrix)
            clip = boundary if clip is None else clip.intersection(boundary)
            matrix = matrix @ mapping
            report["symbols_resolved"] += 1
        norm = float(np.linalg.norm(matrix[:2,:2],2))
        # Strokes are judged on the drawn shapes, where inheritance is resolved.
        stroke_width, handled = 0, False
        if tag not in ("svg","g","use","symbol") and style.get("stroke","none") != "none":
            # A hairline outline (common in exports) does not change the cut beyond the tolerance.
            visible = opacity(style.get("stroke-opacity",1)) != 0
            width = length(style.get("stroke-width",1)) if visible else 0
            if width * norm > tolerance_mm:
                if strokes == "refuse":
                    raise InputError("Convertir les traits graphiques en surfaces avant import.", code="svg_thick_stroke")
                if not math.isfinite(width):
                    raise InputError("Épaisseur de trait non finie.")
                handled = True
                if strokes == "ignore":
                    report["strokes_ignored"] += 1
                else:
                    stroke_width = width
        if tag == "use":
            target = ids.get(reference(el).removeprefix("#"))
            if target is None or not reference(el).startswith("#"):
                raise InputError("Référence <use> introuvable ou externe.")
            if target in using or len(using) >= 16:
                raise InputError("Références <use> circulaires ou trop profondes.")
            offset = np.eye(3)
            offset[:2,2] = [single(el.get("x","0"), "x"), single(el.get("y","0"), "y")]
            if target.tag.rsplit("}",1)[-1] in ("svg","defs"):
                raise InputError("Référence <use> vers un document ou des définitions.")
            # A referenced element ignores its position in <defs> and inherits from the <use>.
            walk(target, matrix @ offset, style, (*using, el, target), viewport_size, clip,
                 el if target.tag.rsplit("}",1)[-1] == "symbol" else None, shown)
            return
        if tag in ("svg","g","symbol"):
            if tag == "svg" and el is not root:
                raise InputError("SVG imbriqué non pris en charge.")
            for child in el:
                walk(child,matrix,style,using,viewport_size,clip,shown=shown)
            return
        kind = tone(style.get("fill","black"), style.get("color","black"))
        # A line has no area: once its thick stroke is converted or ignored there is nothing to fill.
        # Otherwise it stays refused like before, so a forgotten hairline is never dropped silently.
        if kind is not None and not (handled and tag == "line"):
            region = apply(shape(el,tolerance_mm/norm,style.get("fill-rule","nonzero")),matrix)
            if not region.is_valid:
                raise InputError("Surface invalide après transformation.")
            if clip is not None:
                region = region.intersection(clip)
            paint(region, kind)
        if stroke_width:
            # Buffer before the affine map: a nonuniform transform also stretches caps and joins.
            region = apply(stroke_region(el,style,stroke_width,tolerance_mm/norm/2),matrix)
            if clip is not None:
                region = region.intersection(clip)
            paint(region, "metal")
            report["strokes_converted"] += 1
    walk(root,base,{})
    flush_paint()
    envelope = box(0,0,width_mm,height_mm)
    if not metal.is_empty and not envelope.buffer(tolerance_mm).covers(metal):
        raise InputError("Le dessin dépasse le format déclaré ; recadrage explicite nécessaire.")
    # Coordinates are kept in SVG convention (y downward) throughout the worker;
    # DXF exporter reflects y to a conventional physical lower-left origin.
    geometry = metal.intersection(envelope)
    return (geometry, report) if return_report else geometry


def write_svg(path, geometry, width, height, *, units='mm'):
    if units not in ('mm','px'):
        raise InputError('Unité de sortie SVG non prise en charge.')
    paths = []
    for p in polygons(geometry):
        d = []
        for ring in [p.exterior,*p.interiors]:
            pts = shapely.get_coordinates(ring)[:-1]
            d.append("M " + " L ".join(["%.9f,%.9f"] * len(pts)) % tuple(pts.ravel().tolist()) + " Z")
        paths.append(f'<path fill="black" fill-rule="evenodd" d="{" ".join(d)}"/>')
    text = f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}{units}" height="{height}{units}" viewBox="0 0 {width} {height}">' + "".join(paths) + "</svg>"
    path.write_text(text)
    return text
