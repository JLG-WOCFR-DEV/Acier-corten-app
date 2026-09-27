"""Bounded outer-edge follow-up at the previously checked 0.025 load step."""
from .graded_plate import edge_refined_topology, mapped_topology
from .plate_fields import field_deck
from .model import InputError


def topology(level):
    if type(level) is not int or level not in (2, 3):
        raise InputError('Seuls les deux niveaux prévus 2 et 3 sont autorisés')
    previous = edge_refined_topology(2)
    if level == 2:
        return previous
    x, _, z = previous['grading']['vertex_axes_mm']
    midpoint = (x[0]+x[1])/2
    return mapped_topology(sorted([*x, midpoint, -midpoint]), z,
                           'edge-3', element_limit=1944)


def deck(t):
    text = field_deck(t)
    if text.count('0.05, 1, 0.00001, 0.05') != 2:
        raise InputError('Pas de référence inattendu')
    text = text.replace('0.05, 1, 0.00001, 0.05', '0.025, 1, 0.00001, 0.025')
    nodes = sorted(t['nodes'])
    group = '*NSET, NSET=ALLNODES\n'+'\n'.join(
        ', '.join(map(str, nodes[i:i+12])) for i in range(0, len(nodes), 12))+'\n'
    text = text.replace('*STEP, INC=200\n', group+'*STEP, INC=200\n', 1)
    # The last frequency is global: only real step ends are retained for all sets.
    return text.replace('*END STEP\n',
        '*NODE PRINT, NSET=ALLNODES, GLOBAL=YES, FREQUENCY=200\nU\n*END STEP\n')
