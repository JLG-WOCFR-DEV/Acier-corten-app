"""Original, deterministic decorative metal silhouettes (mm, filled = metal).

No supplier artwork or learned geometry. Workshop thresholds are provisional;
geometry controls and DXF reread are applied by the corpus generation command.
"""
from math import dist, sin, pi
from random import Random
from shapely import voronoi_polygons
from shapely.affinity import rotate, translate
from shapely.geometry import box, Polygon, LineString, Point, MultiPoint, MultiPolygon
from shapely.ops import unary_union
from .model import InputError

WIDTH, HEIGHT, MARGIN, GAP = 900, 1800, 45, 30
# Below this length (mm) a cutting segment draws nothing: it is a leftover of the unions
# and roundings. Same length as the mesh contour detail (contour_detail.py).
SHORTEST_SEGMENT = .05
SPECS = [
 ('ramures','Ramures','botanical','Trois branches élancées dessinent une ramure reliée au pourtour.',1),
 ('ramures-dense','Ramures denses','botanical','Variante de Ramures sous 45 % d’ajour : tiges, branches et feuilles plus larges et plus serrées.',1),
 ('feuilles','Feuilles larges','botanical','Grandes feuilles alternées, espacées pour laisser lire leurs silhouettes.',1),
 ('frondes','Frondes jumelles','botanical','Deux frondes verticales composées de folioles fines et régulières.',1),
 ('bambou','Bambou','botanical','Cannes décalées, nœuds et feuilles composent un rideau végétal.',1),
 ('bambou-dense','Bambou serré','botanical','Variante de Bambou sous 45 % d’ajour : cannes deux fois plus larges et feuilles élargies, dégagées des liens.',1),
 ('chevrons','Chevrons','geometric','Des rubans en chevron arrondis rythment toute la hauteur.',1),
 ('treillis','Treillis','geometric','Des ouvertures en losange composent un réseau régulier.',1),
 ('cellules','Cellules','geometric','Une mosaïque de cellules irrégulières, avec une trame de métal continue.',1),
 ('cellules-dense','Cellules épaisses','geometric','Variante de Cellules sous 45 % d’ajour : la même mosaïque avec une trame de métal plus large.',1),
 ('fentes','Fentes décalées','linear','Des fentes longues et arrondies, interrompues selon un rythme décalé.',1),
 ('fentes-1100','Fentes décalées 1100','linear','Les fentes décalées, raccourcies à 300 mm pour tenir au vent sur 1 100 mm de large.',1),
 ('fentes-1200','Fentes décalées 1200','linear','Les fentes décalées, raccourcies à 300 mm pour tenir au vent sur 1 200 mm de large.',1),
 ('lignes-1100','Lignes interrompues 1100','linear','Des bandes horizontales arrondies, coupées par des ponts décalés d’une rangée à l’autre ; 1 100 mm de large.',1),
 ('lignes-1200','Lignes interrompues 1200','linear','Des bandes horizontales arrondies, coupées par des ponts décalés d’une rangée à l’autre ; 1 200 mm de large.',1),
 ('vagues','Ondulations','linear','Des courbes verticales parallèles dessinent un mouvement souple.',1),
 ('gradient','Pluie de lumière','linear','Des perforations circulaires changent progressivement de diamètre.',1),
 ('canopee','Canopée','triptych','Une grande branche traverse trois panneaux dans une composition continue.',3),
 ('canopee-lattes','Canopée sur lattes','triptych','Variante de Canopée sous 45 % d’ajour : une branche plus pleine se détache sur des lattes horizontales.',3),
 ('horizon','Horizon','triptych','Des lignes ondulantes parcourent les trois panneaux sans répétition de tuile.',3),
 ('piquet-fentes','Piquet fentes','linear','Panneau à planter de 1 600 × 500 mm, pique de 200 mm : fentes verticales en deux rangées décalées. Tient le vent provisoire à 5 mm.',1),
 ('piquet-bambou','Piquet bambou','botanical','Panneau à planter de 1 600 × 500 mm, pique de 200 mm : trois cannes sur un socle plein. Tient le vent provisoire à 5 mm.',1),
 ('piquet-graminees','Piquet graminées','botanical','Panneau à planter de 1 600 × 500 mm, pique de 200 mm : brins d’herbe découpés en éventail. Tient le vent provisoire à 5 mm.',1),
]

# Format by motif when it departs from the 900 × 1 800 mm, 3 mm standard: market widths
# 1 100 and 1 200 mm, and stake panels planted `embedment` mm deep. Planted, a stake is a
# console fixed at the ground: at 1 400 mm above it, 3 mm bends under the provisional wind
# (about twice the elastic limit), 5 mm holds it.
STAKE_WIDTH, STAKE_HEIGHT, STAKE_DEPTH = 500, 1600, 200
STAKE = {'width':STAKE_WIDTH,'height':STAKE_HEIGHT,'thickness':5,'embedment':STAKE_DEPTH}
FORMATS={'fentes-1100':{'width':1100},'fentes-1200':{'width':1200},'lignes-1100':{'width':1100},
         'lignes-1200':{'width':1200},'piquet-fentes':STAKE,'piquet-bambou':STAKE,'piquet-graminees':STAKE}


def panel_format(identifier):
    """Width, height, reference thickness (mm) and planted depth (None unless planted) of a motif."""
    return {'width':WIDTH,'height':HEIGHT,'thickness':3,'embedment':None,**FORMATS.get(identifier,{})}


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


def _open_ring(ring):
    # Drops, shortest segment first, the end whose removal moves the contour least;
    # a ring without a too-short segment is returned untouched.
    points=list(ring.coords)[:-1]
    def shift(i):
        a,b=points[i-1],points[(i+1)%len(points)]
        return Point(points[i]).distance(LineString([a,b]))
    while len(points)>3:
        length,i=min((dist(points[i-1],points[i]),i) for i in range(len(points)))
        if length>=SHORTEST_SEGMENT:
            break
        del points[min((i-1)%len(points),i,key=shift)]
    return points


def without_short_segments(metal):
    parts=[Polygon(_open_ring(p.exterior),[_open_ring(r) for r in p.interiors]) for p in getattr(metal,'geoms',[metal])]
    return parts[0] if len(parts)==1 else MultiPolygon(parts)


def frame(x=0, top=MARGIN, bottom=MARGIN):
    return box(x,0,x+WIDTH,HEIGHT).difference(box(x+MARGIN,top,x+WIDTH-MARGIN,HEIGHT-bottom))


def _ramures(stem_width=32, branch_width=24, leaf_size=(105,48), first=220, step=230):
    # Wider top and ground borders: between two posts only they cross the span,
    # so they carry the wind moment at 3 mm (about 65 % of the elastic limit).
    metal=[frame(top=125,bottom=150)]
    for stem,phase in [(200,0),(450,1),(700,2)]:
        def x(y): return stem+45*sin(y/410+phase)
        metal.append(stroke([(x(y),y) for y in range(0,1801,30)],stem_width))
        for index,y in enumerate(range(first,1660,step)):
            side=1 if (index+phase)%2 else -1
            start=(x(y),y)
            end=(min(730,max(170,start[0]+side*125)),y-100)
            metal.append(stroke([start,end],branch_width))
            metal.append(leaf(end[0]+side*25,end[1]-18,*leaf_size,-35 if side>0 else 215))
    return fillet(unary_union(metal)).intersection(box(0,0,WIDTH,HEIGHT))


BINDINGS=(620,1180)


def _bambou(cane=34, twig=20, leaf_size=(105,38), step=280, binding_clearance=0):
    metal=[frame(top=95,bottom=115)]
    for i,base in enumerate([130,340,550,770]):
        slope=[.02,-.025,.03,-.018][i]
        def x(y):return base+slope*(y-900)
        metal.append(stroke([(x(0),0),(x(1800),1800)],cane))
        for j,y in enumerate(range(240+i*33,1680,step)):
            metal.append(stroke([(x(y)-cane/2-8,y),(x(y)+cane/2+8,y)],14))
            side=1 if j%2 else -1
            end=(x(y)+side*70,y-65)
            # A leaf too near a binding would leave a sliver of opening between them.
            if any(abs(end[1]-20-b)<binding_clearance for b in BINDINGS):
                continue
            metal.append(stroke([(x(y),y),end],twig))
            metal.append(leaf(end[0]+side*25,end[1]-20,*leaf_size,-38 if side>0 else 218))
    # Two bindings, as on a bamboo palisade: between two posts the wind moment
    # crosses the panel only through them and the borders (about 65 % of the
    # elastic limit at 3 mm).
    for y in BINDINGS:
        metal.append(stroke([(0,y),(WIDTH,y)],55))
    return unary_union(metal).intersection(box(0,0,WIDTH,HEIGHT))


def _canopy(trunk=64, branch=30, leaf_sizes=((200,90),(145,62))):
    width=3*WIDTH+2*GAP
    plates=unary_union([box(i*(WIDTH+GAP),0,i*(WIDTH+GAP)+WIDTH,HEIGHT) for i in range(3)])
    def y(x):return 1250-700*x/width+110*sin(x/520)
    # A ground strip, a slightly stronger top and a fuller trunk carry the wind
    # moment of each panel between two posts below the elastic limit at 3 mm.
    metal=[frame(i*(WIDTH+GAP),top=60,bottom=90) for i in range(3)]
    metal.append(stroke([(x,y(x)) for x in range(0,width+1,20)],trunk))
    for i,x in enumerate(range(180,width-100,210)):
        sign=-1 if i%2 else 1
        end=(x+55,y(x)+sign*(310+70*sin(x/330)))
        metal.append(stroke([(x,y(x)),(x+30,y(x)+sign*140),end],branch))
        metal.append(leaf(end[0]+45,end[1]+sign*30,*leaf_sizes[0],sign*35))
        metal.append(leaf(x+18,y(x)+sign*155,*leaf_sizes[1],sign*150))
    return fillet(unary_union(metal)).intersection(plates)


def _canopy_slats(slat=36, pitch=90):
    # A fuller branch over horizontal slats: under 45 % open, and the slats
    # cross each panel between its posts.
    width=3*WIDTH+2*GAP
    plates=[box(i*(WIDTH+GAP),0,i*(WIDTH+GAP)+WIDTH,HEIGHT) for i in range(3)]
    slats=unary_union([box(0,y,width,y+slat) for y in range(60+pitch-slat,HEIGHT-90,pitch)])
    inner=unary_union([p.buffer(-MARGIN) for p in plates])
    branch=_canopy(trunk=110,branch=50,leaf_sizes=((260,130),(200,95)))
    return fillet(unary_union([branch,slats.intersection(inner)]),8).intersection(unary_union(plates))


def _cells(web):
    plate=box(0,0,WIDTH,HEIGHT)
    rng=Random(2519)
    centers=[(x+rng.uniform(-30,30),y+rng.uniform(-45,45)) for x in range(50,901,180) for y in range(50,1801,200)]
    cells=voronoi_polygons(MultiPoint(centers),extend_to=plate)
    inset=box(MARGIN,MARGIN,WIDTH-MARGIN,HEIGHT-MARGIN)
    holes=[]
    for cell in cells.geoms:
        opening=cell.intersection(inset).buffer(-web,join_style=2).buffer(-4).buffer(4)
        if not opening.is_empty and opening.area>1800:
            holes.append(opening)
    return plate.difference(unary_union(holes))


def _slots(width, length=410):
    # Between two posts, only the horizontal bands between slot rows carry the wind:
    # a wider panel needs shorter slots (300 mm keeps 1 200 mm below the elastic limit at 3 mm).
    holes=[]
    for i,x in enumerate(range(110,width-80,100)):
        for j in range(3):
            y=105+j*550+(i%2)*65
            holes.append(stroke([(x,y),(x,y+length)],38))
    return holes


def _lines(width, slot=32, pitch=75, bridge=45, pieces=3):
    # Horizontal slots, never longer than a third of the width: a long thin rib twists
    # at cutting. Bridges shift by half a piece from one row to the next.
    holes=[]
    left,right=110,width-110
    piece=(right-left-(pieces-1)*bridge)/pieces
    for j,y in enumerate(range(120,HEIGHT-110,pitch)):
        start=left-(piece+bridge)/2 if j%2 else left
        for k in range(pieces+1):
            a=max(left,start+k*(piece+bridge))
            b=min(right,start+k*(piece+bridge)+piece)
            if b-a>=2*slot:
                holes.append(stroke([(a+slot/2,y),(b-slot/2,y)],slot))
    return holes


def _stake_body(base):
    # Border above ground, a solid base band just above it, and two pointed spikes in the soil:
    # planted, the panel bends most at the ground, where the base band gives the whole width.
    ground=STAKE_HEIGHT-STAKE_DEPTH
    frame=box(0,0,STAKE_WIDTH,ground).difference(box(MARGIN,MARGIN,STAKE_WIDTH-MARGIN,ground-base))
    spikes=[Polygon([(x,ground),(x+110,ground),(x+110,STAKE_HEIGHT-60),(x+70,STAKE_HEIGHT),(x+40,STAKE_HEIGHT),
                     (x,STAKE_HEIGHT-60)]) for x in (40,STAKE_WIDTH-150)]
    return frame,unary_union(spikes)


def _stake_slots(base=150, slot=38, columns=4):
    # Vertical ribs carry the planted panel; each slot is cut in two, offset from its neighbour.
    frame,spikes=_stake_body(base)
    ground=STAKE_HEIGHT-STAKE_DEPTH
    top,bottom=MARGIN+55,ground-base-55
    middle=(top+bottom)/2
    holes=[]
    for i in range(columns):
        x=MARGIN+(STAKE_WIDTH-2*MARGIN)*(i+.5)/columns
        cut=middle+(70 if i%2 else -70)
        holes+=[stroke([(x,top),(x,cut-35)],slot),stroke([(x,cut+35),(x,bottom)],slot)]
    return unary_union([box(0,0,STAKE_WIDTH,ground).difference(unary_union(holes)),spikes])


def _stake_bamboo(base=300, cane=58):
    # A taller base band: the three canes alone would bend just above a short one.
    frame,spikes=_stake_body(base)
    top,bottom=MARGIN,STAKE_HEIGHT-STAKE_DEPTH-base
    metal=[frame,spikes]
    for i,(x0,slope) in enumerate(((125,.012),(250,-.01),(375,.008))):
        def x(y):return x0+slope*(y-700)
        metal.append(stroke([(x(top-5),top-5),(x(bottom+5),bottom+5)],cane))
        for j,y in enumerate(range(200+i*70,bottom-80,260)):
            metal.append(stroke([(x(y)-cane/2-8,y),(x(y)+cane/2+8,y)],14))
            side=1 if (i+j)%2 else -1
            end=(x(y)+side*(cane/2+30),y-50)
            metal.append(stroke([(x(y),y),end],18))
            metal.append(leaf(end[0]+side*24,end[1]-16,90,36,-38 if side>0 else 218))
    return fillet(unary_union(metal),8).intersection(box(0,0,STAKE_WIDTH,STAKE_HEIGHT))


def _stake_grasses(base=150):
    # Tapered blades cut out in a fan; they never cross, so the metal between them stays whole.
    _,spikes=_stake_body(base)
    ground=STAKE_HEIGHT-STAKE_DEPTH
    y0=ground-base-30
    holes=[]
    for x0,lean,length in ((95,-30,760),(155,-15,960),(215,-5,1110),(285,5,1040),(345,15,880),(405,30,700)):
        points=[(x0+lean*(t**1.5),y0-length*t) for t in [i/24 for i in range(25)]]
        holes.append(unary_union([stroke([points[i],points[i+1]],max(13,30*(1-i/24))) for i in range(24)]))
    return unary_union([box(0,0,STAKE_WIDTH,ground).difference(unary_union(holes)),spikes])


def _build(identifier):
    if identifier=='piquet-fentes':
        return _stake_slots()
    if identifier=='piquet-bambou':
        return _stake_bamboo()
    if identifier=='piquet-graminees':
        return _stake_grasses()
    width=panel_format(identifier)['width']
    plate=box(0,0,width,HEIGHT)
    if identifier.startswith('fentes-'):
        return plate.difference(unary_union(_slots(width,300)))
    if identifier.startswith('lignes-'):
        return plate.difference(unary_union(_lines(width)))
    if identifier=='ramures':
        return _ramures()
    if identifier=='bambou':
        return _bambou()
    if identifier=='canopee':
        return _canopy()
    # Variants under 45 % open (market study of 26 October 2026): same composition, more metal.
    if identifier=='ramures-dense':
        return _ramures(stem_width=64,branch_width=44,leaf_size=(160,86),first=190,step=140)
    if identifier=='bambou-dense':
        return fillet(_bambou(cane=70,twig=30,leaf_size=(140,60),step=200,binding_clearance=110),8)
    if identifier=='cellules-dense':
        return _cells(27)
    if identifier=='canopee-lattes':
        return _canopy_slats()
    if identifier=='cellules':
        return _cells(14)
    holes=[]
    if identifier=='feuilles':
        holes=[leaf(x,y,220,100,-52 if (i+j)%2 else 52) for i,x in enumerate([175,450,725]) for j,y in enumerate(range(175,1700,230))]
    elif identifier=='frondes':
        holes=[leaf(stem+side*95,y,154,40,side*-24) for stem in (265,635) for y in range(150,1710,120) for side in (-1,1)]
    elif identifier=='chevrons':
        holes=[stroke([(115,y),(450,y+100),(785,y)],44) for y in range(140,1630,180)]
    elif identifier=='treillis':
        holes=[Polygon([(x-75,y),(x,y-95),(x+75,y),(x,y+95)]) for x in (150,350,550,750) for y in range(180,1660,225)]
    elif identifier=='fentes':
        holes=_slots(WIDTH)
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
    else:
        raise InputError('Motif décoratif inconnu')
    return plate.difference(unary_union(holes))


def build(identifier):
    return without_short_segments(_build(identifier))
