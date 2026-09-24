"""Bounded synthetic nonlinearity. Not a property of the user's plate.

The numbers below are fixed before any solve. The material is fictional.
DKT and S6 decks are not reused.
"""
from pathlib import Path
import json
import subprocess

from .model import InputError
from .solver_runner import CALCULIX

# Fixed before the solves. Millimetres, newtons, megapascals.
FICTIONAL = {
    'name': 'matière fictive — aucun certificat',
    'E_MPa': 210_000.0,
    'poisson': 0.0,
    'yield_MPa': 250.0,
    'hardening': 'parfaitement plastique',
}
LENGTH_MM = 10.0
SECTION_MM = 10.0
TOLERANCE = 0.01
SMALL_STRETCH = 0.001
LARGE_STRETCH = 0.2
IMAGE = CALCULIX


def elastic_displacement_mm(length_mm=LENGTH_MM):
    return FICTIONAL['yield_MPa'] / FICTIONAL['E_MPa'] * length_mm


def residual_displacement_mm(imposed_mm, length_mm=LENGTH_MM):
    """Unload to zero force after a uniaxial imposed elongation.

    Below yield the residual is zero. Above yield, perfect plasticity unloads
    elastically from the yield stress, so the residual is the imposed
    elongation minus the elastic elongation at yield.
    """
    if imposed_mm < 0:
        raise InputError('Un allongement imposé négatif n’est pas dans le protocole')
    limit = elastic_displacement_mm(length_mm)
    if imposed_mm <= limit:
        return 0.0
    return imposed_mm - limit


def linear_force_N(imposed_mm, length_mm=LENGTH_MM, side_mm=SECTION_MM):
    area = side_mm * side_mm
    return FICTIONAL['E_MPa'] * area * imposed_mm / length_mm


def green_nominal_force_N(imposed_mm, length_mm=LENGTH_MM, side_mm=SECTION_MM):
    """Saint-Venant-Kirchhoff uniaxial force on the original area, Poisson zero.

    CalculiX 2.20, sections 6.8.1 and 6.9.1: *ELASTIC keeps the quadratic
    strain potential; NLGEOM uses the Lagrangian strain and prints Cauchy
    stress, while the nodal force is the nominal force. This is not the
    Ciarlet model, which the manual requires under another name.
    """
    stretch = 1.0 + imposed_mm / length_mm
    green = 0.5 * (stretch * stretch - 1.0)
    second_piola = FICTIONAL['E_MPa'] * green
    area = side_mm * side_mm
    return stretch * second_piola * area


def fatigue_conclusion(cycles):
    raise InputError(
        'Aucun protocole de fatigue n’est défini. Le nombre de cycles saisi reste informatif '
        f'({cycles}) et ne produit ni durée de vie ni endommagement.')


def combined_plastic_large_strain():
    return {
        'status': 'blocked',
        'reason': ('La plasticité incrémentale et la grande déformation ont des références séparées. '
                   'Leur réunion n’a pas de référence propre dans ce protocole, donc aucun calcul combiné n’est lancé.'),
    }


def _node_id(i, j, k, nx, ny):
    return 1 + i + (nx + 1) * j + (nx + 1) * (ny + 1) * k


def write_bar(path, *, elements, imposed_mm, plastic, geometric, direct=False):
    """One or more C3D8 bricks along X. Symmetry on the three back faces."""
    if elements < 1:
        raise InputError('Au moins un élément est requis')
    nx = elements
    ny = nz = 1
    length, side = LENGTH_MM, SECTION_MM
    lines = ['*HEADING', 'Barre uniaxiale fictive. Ce n’est pas le panneau.', '*NODE']
    nodes = {}
    for k in range(nz + 1):
        for j in range(ny + 1):
            for i in range(nx + 1):
                number = _node_id(i, j, k, nx, ny)
                point = (length * i / nx, side * j / ny, side * k / nz)
                nodes[number] = (i, j, k, point)
                lines.append(f'{number}, {point[0]:.14g}, {point[1]:.14g}, {point[2]:.14g}')
    lines.append('*ELEMENT, TYPE=C3D8, ELSET=BAR')
    for k in range(nz):
        for j in range(ny):
            for i in range(nx):
                corners = [_node_id(i + a, j + b, k + c, nx, ny)
                           for a, b, c in ((0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0),
                                           (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1))]
                lines.append(str(i + 1 + nx * j + nx * ny * k) + ', ' + ', '.join(map(str, corners)))
    fixed = [number for number, (i, _j, _k, _p) in nodes.items() if i == 0]
    loaded = [number for number, (i, _j, _k, _p) in nodes.items() if i == nx]
    y0 = [number for number, (_i, j, _k, _p) in nodes.items() if j == 0]
    z0 = [number for number, (_i, _j, k, _p) in nodes.items() if k == 0]
    def nset(name, values):
        lines.append(f'*NSET, NSET={name}')
        lines.extend(', '.join(map(str, values[i:i + 12])) for i in range(0, len(values), 12))
    nset('FIXED', fixed)
    nset('LOADED', loaded)
    nset('Y0', y0)
    nset('Z0', z0)
    lines += ['*MATERIAL, NAME=FICTION', '*ELASTIC',
              f'{FICTIONAL["E_MPa"]:.14g}, {FICTIONAL["poisson"]:.14g}']
    if plastic:
        lines += ['*PLASTIC', f'{FICTIONAL["yield_MPa"]:.14g}, 0.', f'{FICTIONAL["yield_MPa"]:.14g}, 1.']
    lines += ['*SOLID SECTION, ELSET=BAR, MATERIAL=FICTION', '*BOUNDARY',
              'FIXED, 1, 1', 'Y0, 2, 2', 'Z0, 3, 3']
    step = '*STEP, NLGEOM' if geometric else '*STEP'
    prints = ['*NODE PRINT, NSET=LOADED', 'U', '*NODE PRINT, NSET=LOADED', 'RF',
              '*NODE PRINT, NSET=FIXED', 'RF']
    static = '*STATIC, DIRECT' if direct else '*STATIC'
    lines += [step, static, '0.2, 1.', '*BOUNDARY', f'LOADED, 1, 1, {imposed_mm:.14g}', *prints, '*END STEP']
    if plastic:
        lines += ['*STEP', static, '0.2, 1.', '*BOUNDARY, OP=NEW',
                  'FIXED, 1, 1', 'Y0, 2, 2', 'Z0, 3, 3', *prints, '*END STEP']
    text = '\n'.join(lines) + '\n'
    if 'DKT' in text or 'S6' in text or 'MECA_STATIQUE' in text:
        raise InputError('Le jeu d’essai a réutilisé une coque du panneau')
    Path(path).write_text(text)
    return text


def _time_of(header):
    token = header.rsplit('time', 1)[-1].strip()
    return float(token.split()[0])


def _blocks(text):
    rows = []
    header = None
    for line in text.splitlines():
        if 'for set' in line and 'time' in line:
            header = line.strip()
            continue
        if header and line.strip():
            parts = line.split()
            if len(parts) >= 4:
                try:
                    rows.append((header, int(parts[0]), float(parts[1]), float(parts[2]), float(parts[3])))
                except ValueError:
                    continue
    return rows


def _phase_at(phases, time):
    chosen = [phase for phase in phases if abs(phase['time'] - time) <= 1e-6]
    if not chosen:
        raise InputError(f'L’instant {time:g} n’a pas été calculé')
    return chosen[-1]


def read_results(dat_text):
    """Return one record per printed block, in file order."""
    grouped = []
    current = None
    for header, _node, x, y, z in _blocks(dat_text):
        if current is None or current['header'] != header:
            current = {'header': header, 'values': []}
            grouped.append(current)
        current['values'].append((x, y, z))
    phases = []
    index = 0
    while index < len(grouped):
        window = grouped[index:index + 3]
        if len(window) < 3:
            break
        displacement, loaded_force, fixed_force = window
        if not displacement['header'].startswith('displacements') or 'LOADED' not in displacement['header']:
            index += 1
            continue
        ux = sum(item[0] for item in displacement['values']) / len(displacement['values'])
        loaded = sum(item[0] for item in loaded_force['values'])
        fixed = sum(item[0] for item in fixed_force['values'])
        phases.append({'time': _time_of(displacement['header']), 'ux_mm': ux,
                       'loaded_force_N': loaded, 'fixed_force_N': fixed, 'equilibrium_N': loaded + fixed})
        index += 3
    if not phases:
        raise InputError('Aucun incrément exploitable dans le fichier de résultats')
    return phases


def run_calculix(folder):
    folder = Path(folder)
    completed = subprocess.run(
        ['docker', 'run', '--rm', '--pull=never', '--network', 'none', '-v', f'{folder.resolve()}:/work',
         '-w', '/work', IMAGE, 'bar'],
        capture_output=True, timeout=120)
    (folder/'calculix.stdout').write_bytes(completed.stdout)
    (folder/'calculix.stderr').write_bytes(completed.stderr)
    dat = folder/'bar.dat'
    sta = folder/'bar.sta'
    if completed.returncode or not dat.is_file() or b'Job finished' not in (completed.stdout + completed.stderr):
        tail = (completed.stderr or completed.stdout).decode(errors='replace')[-1500:]
        raise InputError(f'CalculiX n’a pas terminé l’incrément : {tail}')
    if not sta.is_file():
        raise InputError('Le journal d’incréments est absent')
    return read_results(dat.read_text(errors='replace'))


def _accept(actual, expected, scale):
    return abs(actual - expected) <= TOLERANCE * scale


def plastic_case(folder, elements, imposed_mm):
    folder = Path(folder)
    folder.mkdir(parents=True)
    write_bar(folder/'bar.inp', elements=elements, imposed_mm=imposed_mm, plastic=True, geometric=False)
    phases = run_calculix(folder)
    # CalculiX accumulates the step time: the load finishes at 1 and the unload at 2.
    loaded = _phase_at(phases, 1.0)
    unloaded = _phase_at(phases, 2.0)
    expected = residual_displacement_mm(imposed_mm)
    scale = elastic_displacement_mm()
    force = FICTIONAL['yield_MPa'] * SECTION_MM * SECTION_MM
    return {
        'elements': elements,
        'imposed_mm': imposed_mm,
        'phases': phases,
        'residual_mm': unloaded['ux_mm'],
        'expected_residual_mm': expected,
        'residual_ok': _accept(unloaded['ux_mm'], expected, scale),
        'load_displacement_ok': _accept(loaded['ux_mm'], imposed_mm, scale),
        'equilibrium_ok': abs(loaded['equilibrium_N']) <= TOLERANCE * force and abs(unloaded['equilibrium_N']) <= TOLERANCE * force,
        'calculated_phases': len(phases),
    }


def geometric_case(folder, imposed_mm, geometric, direct=False):
    folder = Path(folder)
    folder.mkdir(parents=True)
    text = write_bar(folder/'bar.inp', elements=1, imposed_mm=imposed_mm, plastic=False, geometric=geometric, direct=direct)
    if '*PLASTIC' in text:
        raise InputError('La grande déformation ne doit pas contenir la plasticité')
    phases = run_calculix(folder)
    loaded = _phase_at(phases, 1.0)
    reference = green_nominal_force_N(imposed_mm) if geometric else linear_force_N(imposed_mm)
    scale = max(abs(linear_force_N(imposed_mm)), 1.0)
    return {
        'geometric': geometric,
        'imposed_mm': imposed_mm,
        'force_N': loaded['loaded_force_N'],
        'reference_N': reference,
        'force_ok': _accept(loaded['loaded_force_N'], reference, scale),
        'equilibrium_ok': abs(loaded['equilibrium_N']) <= TOLERANCE * scale,
        'phases': phases,
        'calculated_phases': len(phases),
    }
