"""Génération des jeux d'essai, sans prétendre à un dimensionnement.

mm / N / MPa, encastrement de tout le bord y=0, pression constante sur le
métal restant. Ce montage est un benchmark numérique, pas la pose envisagée.
"""
import json
import math
from pathlib import Path


def write_decks(mesh_path, out, thickness=3., pressure=0.0000001):
    if not all(math.isfinite(x) and x > 0 for x in (thickness, pressure)):
        raise ValueError("Épaisseur et pression finies, strictement positives requises.")
    mesh = json.loads(Path(mesh_path).read_text())
    if not mesh["quality"]["passed_basic_checks"]:
        raise ValueError("Maillage non accepté par les contrôles de base.")
    nodes = {int(k):v for k,v in mesh["nodes"].items()}
    triangles = mesh["triangles"]
    fixed = mesh["fixed_bottom_nodes"]
    if not fixed:
        raise ValueError("Pas de bord y=0 à encastrer dans ce benchmark.")
    out = Path(out)
    out.mkdir(parents=True,exist_ok=True)
    metadata = {"status":"benchmark_inputs_only", "units":"mm,N,MPa",
        "thickness_mm":thickness,"E_MPa":210000,"poisson":0.3,"pressure_MPa":pressure,
        "loaded_area_mm2":mesh["quality"]["mesh_area_mm2"],
        "expected_force_magnitude_N":pressure*mesh["quality"]["mesh_area_mm2"],
        "supports":"Tout le bord inférieur y=0 encastré, hypothèse expérimentale",
        "limits":"Pas de poids propre, pas de vent normatif, pas de vérification des assemblages ou de résistance."}
    # CalculiX S6 : add shared midside nodes explicitly; Aster uses DKT TRIA3.
    quadratic = dict(nodes)
    mid = {}
    qtris = []
    next_node = max(nodes) + 1
    for tri in triangles:
        mids = []
        for i in range(3):
            edge = tuple(sorted((tri[i],tri[(i+1)%3])))
            if edge not in mid:
                tag = next_node
                next_node += 1
                quadratic[tag] = [(a+b)/2 for a,b in zip(nodes[edge[0]],nodes[edge[1]])]
                mid[edge] = tag
            mids.append(mid[edge])
        qtris.append(tri+mids)
    fixed_q = [n for n,xyz in quadratic.items() if abs(xyz[1])<1e-7]
    rows = ["*HEADING","Acier-corten-app BENCHMARK ONLY - NO PRODUCTION VALIDATION","*NODE,NSET=ALLN"]
    rows += [f"{n}, {x:.12g}, {y:.12g}, {z:.12g}" for n,(x,y,z) in quadratic.items()]
    rows += ["*ELEMENT,TYPE=S6,ELSET=PLATE"]
    rows += [f"{i}, "+", ".join(map(str,tri)) for i,tri in enumerate(qtris,1)]
    rows += ["*NSET,NSET=FIXED"]
    rows += [", ".join(map(str,fixed_q[i:i+12])) for i in range(0,len(fixed_q),12)]
    rows += ["*MATERIAL,NAME=STEEL","*ELASTIC","210000., 0.3",
        "*SHELL SECTION,ELSET=PLATE,MATERIAL=STEEL",str(thickness),
        "*BOUNDARY","FIXED,1,6","*STEP","*STATIC","*DLOAD",f"PLATE,P,{pressure}",
        "*NODE PRINT,NSET=ALLN","U","*NODE PRINT,NSET=FIXED","RF","*NODE FILE","U","*END STEP"]
    (out/"panel.inp").write_text("\n".join(rows)+"\n")
    mail = ["TITRE","Acier-corten-app BENCHMARK ONLY","FINSF","COOR_3D"]
    mail += [f"N{n} {x:.12g} {y:.12g} {z:.12g}" for n,(x,y,z) in nodes.items()]
    mail += ["FINSF","TRIA3"]
    mail += [f"M{i} "+" ".join(f"N{n}" for n in tri) for i,tri in enumerate(triangles,1)]
    mail += ["FINSF","GROUP_MA","PLATE"]+[f"M{i}" for i in range(1,len(triangles)+1)]
    mail += ["FINSF","GROUP_NO","ALLN"]+[f"N{n}" for n in nodes]
    mail += ["FINSF","GROUP_NO","FIXED"]+[f"N{n}" for n in fixed]+["FINSF","FIN"]
    (out/"panel.mail").write_text("\n".join(mail)+"\n")
    comm = f'''DEBUT()
mesh = LIRE_MAILLAGE(FORMAT='ASTER', UNITE=20)
model = AFFE_MODELE(MAILLAGE=mesh, AFFE=_F(GROUP_MA='PLATE', PHENOMENE='MECANIQUE', MODELISATION='DKT'))
steel = DEFI_MATERIAU(ELAS=_F(E=210000.0, NU=0.3))
mat = AFFE_MATERIAU(MAILLAGE=mesh, AFFE=_F(TOUT='OUI', MATER=steel))
shell = AFFE_CARA_ELEM(MODELE=model, COQUE=_F(GROUP_MA='PLATE', EPAIS={thickness}))
load = AFFE_CHAR_MECA(MODELE=model,
    DDL_IMPO=_F(GROUP_NO='FIXED', DX=0., DY=0., DZ=0., DRX=0., DRY=0., DRZ=0.),
    PRES_REP=_F(GROUP_MA='PLATE', PRES={pressure}))
res = MECA_STATIQUE(MODELE=model, CHAM_MATER=mat, CARA_ELEM=shell, EXCIT=_F(CHARGE=load))
res = CALC_CHAMP(reuse=res, RESULTAT=res, FORCE='REAC_NODA')
disp = POST_RELEVE_T(ACTION=_F(INTITULE='displacements', OPERATION='EXTRACTION', RESULTAT=res, NOM_CHAM='DEPL', GROUP_NO='ALLN', NOM_CMP=('DX','DY','DZ')))
reac = POST_RELEVE_T(ACTION=_F(INTITULE='reactions', OPERATION='EXTRACTION', RESULTAT=res, NOM_CHAM='REAC_NODA', GROUP_NO='FIXED', NOM_CMP=('DX','DY','DZ')))
IMPR_TABLE(TABLE=disp, UNITE=80, FORMAT='TABLEAU')
IMPR_TABLE(TABLE=reac, UNITE=81, FORMAT='TABLEAU')
FIN()
'''
    (out/"panel.comm").write_text(comm)
    (out/"panel.export").write_text("""P actions make_etude
P version stable
P mode interactif
P memory_limit 2048
P time_limit 300
A memjeveux 256
A tpmax 300
F comm panel.comm D 1
F mmed panel.mail D 20
F mess panel.mess R 6
F libr aster-displacements.txt R 80
F libr aster-reactions.txt R 81
""")
    (out/"benchmark.json").write_text(json.dumps(metadata,indent=2,ensure_ascii=False))
    return metadata
