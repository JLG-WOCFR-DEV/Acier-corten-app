"""Original, deterministic decorative metal silhouettes (mm, filled = metal).

No supplier artwork or learned geometry. Workshop thresholds are provisional;
geometry controls and DXF reread are applied by the corpus generation command.
"""
from math import sin, cos, pi
from random import Random
from shapely import voronoi_polygons
from shapely.affinity import rotate, translate
from shapely.geometry import box, Polygon, LineString, Point, MultiPoint
from shapely.ops import unary_union
from .model import InputError

WIDTH, HEIGHT, MARGIN, GAP = 900, 1800, 45, 30
SPECS = [
 ('ramures','Ramures','botanical','Trois branches élancées dessinent une ramure reliée au pourtour.',1),
 ('feuilles','Feuilles larges','botanical','Grandes feuilles alternées, espacées pour laisser lire leurs silhouettes.',1),
 ('frondes','Frondes jumelles','botanical','Deux frondes verticales composées de folioles fines et régulières.',1),
 ('bambou','Bambou','botanical','Cannes décalées, nœuds et feuilles composent un rideau végétal.',1),
 ('chevrons','Chevrons','geometric','Des rubans en chevron arrondis rythment toute la hauteur.',1),
 ('treillis','Treillis','geometric','Des ouvertures en losange composent un réseau régulier.',1),
 ('cellules','Cellules','geometric','Une mosaïque de cellules irrégulières, avec une trame de métal continue.',1),
 ('fentes','Fentes décalées','linear','Des fentes longues et arrondies, interrompues selon un rythme décalé.',1),
 ('vagues','Ondulations','linear','Des courbes verticales parallèles dessinent un mouvement souple.',1),
 ('gradient','Pluie de lumière','linear','Des perforations circulaires changent progressivement de diamètre.',1),
 ('canopee','Canopée','triptych','Une grande branche traverse trois panneaux dans une composition continue.',3),
 ('horizon','Horizon','triptych','Des lignes ondulantes parcourent les trois panneaux sans répétition de tuile.',3),
]


def leaf(cx, cy, length, width, angle=0):
    # A closed pointed leaf, sampled identically on every generation.
    upper=[(-length/2+length*i/24, width/2*sin(pi*i/24)) for i in range(25)]
    lower=[(-length/2+length*i/24, -width/2*sin(pi*i/24)) for i in range(23,0,-1)]
    return translate(rotate(Polygon(upper+lower),angle,origin=(0,0)),cx,cy)


def stroke(points, width):
    return LineString(points).buffer(width/2, quad_segs=8)


def fillet(metal, radius=4):
    # Rounds the metal crotches and closes near-contacts, so no cutout keeps
    # a tip or neck narrower than the minimum opening; never removes metal.
    return metal.union(metal.buffer(radius).buffer(-radius))


def frame(x=0, top=MARGIN, bottom=MARGIN):
    return box(x,0,x+WIDTH,HEIGHT).difference(box(x+MARGIN,top,x+WIDTH-MARGIN,HEIGHT-bottom))


def _ramures():
    # Wider top and ground borders: between two posts only they cross the span,
    # so they carry the wind moment at 3 mm (about 65 % of the elastic limit).
    metal=[frame(top=125,bottom=150)]
    for stem,phase in [(200,0),(450,1),(700,2)]:
        def x(y): return stem+45*sin(y/410+phase)
        metal.append(stroke([(x(y),y) for y in range(0,1801,30)],32))
        for index,y in enumerate(range(220,1660,230)):
            side=1 if (index+phase)%2 else -1
            start=(x(y),y);end=(min(730,max(170,start[0]+side*125)),y-100)
            metal.append(stroke([start,end],24))
            metal.append(leaf(end[0]+side*25,end[1]-18,105,48,-35 if side>0 else 215))
    return fillet(unary_union(metal)).intersection(box(0,0,WIDTH,HEIGHT))


def _bambou():
    metal=[frame(top=95,bottom=115)]
    for i,base in enumerate([130,340,550,770]):
        slope=[.02,-.025,.03,-.018][i]
        def x(y):return base+slope*(y-900)
        metal.append(stroke([(x(0),0),(x(1800),1800)],34))
        for j,y in enumerate(range(240+i*33,1680,280)):
            metal.append(stroke([(x(y)-25,y),(x(y)+25,y)],14))
            side=1 if j%2 else -1
            end=(x(y)+side*70,y-65)
            metal.append(stroke([(x(y),y),end],20))
            metal.append(leaf(end[0]+side*25,end[1]-20,105,38,-38 if side>0 else 218))
    # Two bindings, as on a bamboo palisade: between two posts the wind moment
    # crosses the panel only through them and the borders (about 65 % of the
    # elastic limit at 3 mm).
    for y in (620,1180):
        metal.append(stroke([(0,y),(WIDTH,y)],55))
    return unary_union(metal).intersection(box(0,0,WIDTH,HEIGHT))


def _canopy():
    width=3*WIDTH+2*GAP
    plates=unary_union([box(i*(WIDTH+GAP),0,i*(WIDTH+GAP)+WIDTH,HEIGHT) for i in range(3)])
    def y(x):return 1250-700*x/width+110*sin(x/520)
    # A ground strip, a slightly stronger top and a fuller trunk carry the wind
    # moment of each panel between two posts below the elastic limit at 3 mm.
    metal=[frame(i*(WIDTH+GAP),top=60,bottom=90) for i in range(3)]
    metal.append(stroke([(x,y(x)) for x in range(0,width+1,20)],64))
    for i,x in enumerate(range(180,width-100,210)):
        sign=-1 if i%2 else 1
        end=(x+55,y(x)+sign*(310+70*sin(x/330)))
        metal.append(stroke([(x,y(x)),(x+30,y(x)+sign*140),end],30))
        metal.append(leaf(end[0]+45,end[1]+sign*30,200,90,sign*35))
        metal.append(leaf(x+18,y(x)+sign*155,145,62,sign*150))
    return fillet(unary_union(metal)).intersection(plates)


def build(identifier):
    plate=box(0,0,WIDTH,HEIGHT)
    if identifier=='ramures':return _ramures()
    if identifier=='bambou':return _bambou()
    if identifier=='canopee':return _canopy()
    holes=[]
    if identifier=='feuilles':
        holes=[leaf(x,y,220,100,-52 if (i+j)%2 else 52) for i,x in enumerate([175,450,725]) for j,y in enumerate(range(175,1700,230))]
    elif identifier=='frondes':
        holes=[leaf(stem+side*95,y,154,40,side*-24) for stem in (265,635) for y in range(150,1710,120) for side in (-1,1)]
    elif identifier=='chevrons':
        holes=[stroke([(115,y),(450,y+100),(785,y)],44) for y in range(140,1630,180)]
    elif identifier=='treillis':
        holes=[Polygon([(x-75,y),(x,y-95),(x+75,y),(x,y+95)]) for x in (150,350,550,750) for y in range(180,1660,225)]
    elif identifier=='cellules':
        rng=Random(2519)
        centers=[(x+rng.uniform(-30,30),y+rng.uniform(-45,45)) for x in range(50,901,180) for y in range(50,1801,200)]
        cells=voronoi_polygons(MultiPoint(centers),extend_to=plate)
        inset=box(MARGIN,MARGIN,WIDTH-MARGIN,HEIGHT-MARGIN)
        for cell in cells.geoms:
            opening=cell.intersection(inset).buffer(-14,join_style=2).buffer(-4).buffer(4)
            if not opening.is_empty and opening.area>1800:holes.append(opening)
    elif identifier=='fentes':
        for i,x in enumerate(range(110,820,100)):
            for j in range(3):
                y=105+j*550+(i%2)*65
                holes.append(stroke([(x,y),(x,y+410)],38))
    elif identifier=='vagues':
        for base in range(110,820,100):
            holes.append(stroke([(base+26*sin(y/185),y) for y in range(90,1711,20)],30))
    elif identifier=='gradient':
        for x in range(90,811,80):
            for y in range(90,1729,78):
                radius=8+22*(.5+.5*sin(y/390+x/850))**1.8
                holes.append(Point(x,y).buffer(radius,quad_segs=12))
    elif identifier=='horizon':
        width=3*WIDTH+2*GAP
        plates=[box(i*(WIDTH+GAP),0,i*(WIDTH+GAP)+WIDTH,HEIGHT) for i in range(3)]
        ribbons=[stroke([(x,y+60*sin(x/400)+32*sin(x/170)) for x in range(0,width+1,20)],45) for y in range(160,1690,170)]
        return unary_union([p.difference(unary_union(ribbons).intersection(p.buffer(-MARGIN))) for p in plates])
    else:raise InputError('Motif décoratif inconnu')
    return plate.difference(unary_union(holes))
