"""Central conversions for the mm/N/MPa convention; mass stays in kg."""

def metres_to_mm(value):
    return value * 1000


def pascals_to_MPa(value):
    return value / 1e6


def mass_kg(area_mm2, thickness_mm, density_kg_m3):
    return area_mm2 * thickness_mm * density_kg_m3 * 1e-9


def gravity_traction_N_mm2(thickness_mm, density_kg_m3, acceleration_m_s2):
    return [mass_kg(1, thickness_mm, density_kg_m3) * x for x in acceleration_m_s2]
