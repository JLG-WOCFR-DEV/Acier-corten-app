from dataclasses import dataclass, asdict
from math import isfinite

IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg", ".webp")


class InputError(ValueError):
    """Entrée non prise en charge ou ambiguë : jamais réparée silencieusement."""

    def __init__(self, message='', *args, code=None):
        super().__init__(message, *args)
        self.code = code


class FutureSchema(InputError):
    """Document lisible plus récent que ce programme. Il ne doit pas être écrasé."""

    def __init__(self, message):
        super().__init__(message, code='future_schema')


@dataclass(frozen=True)
class Settings:
    panel_width_mm: float = 900
    panel_height_mm: float = 1800
    panels: int = 1
    gap_mm: float = 30
    thickness_mm: float = 3
    density_kg_m3: float = 7850
    tolerance_mm: float = 0.15
    ligament_alert_mm: float = 8
    hole_alert_mm: float = 3
    profile_name: str = "DEMONSTRATION — règles Oxymax non confirmées"

    def __post_init__(self):
        if self.panels not in (1, 2, 3):
            raise InputError("Une composition comporte 1 à 3 panneaux.")
        for key, value in asdict(self).items():
            if isinstance(value, (int, float)):
                if isinstance(value, bool) or not isfinite(value) or value < 0 or (key != "gap_mm" and value == 0):
                    raise InputError(f"Valeur invalide : {key}")
        if self.tolerance_mm > min(self.panel_width_mm, self.panel_height_mm) / 100:
            raise InputError("Tolérance trop grande pour les dimensions du panneau.")

    @property
    def width_mm(self):
        return self.panels * self.panel_width_mm + (self.panels - 1) * self.gap_mm
