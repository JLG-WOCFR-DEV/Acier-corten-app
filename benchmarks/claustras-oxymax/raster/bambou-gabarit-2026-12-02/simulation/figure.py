"""Carte et projection orthographique de la surface moyenne du maillage fin."""
import numpy as np
from PIL import Image, ImageDraw, ImageFont


def render(field, run, path):
    xy, tri, down = field
    image = Image.new("RGB", (1480, 825), "#faf9f5")
    draw = ImageDraw.Draw(image)

    def label(point, text, size, **kwargs):
        draw.text(point, text, font=ImageFont.truetype("LiberationSans-Regular.ttf", size),
                  fill=kwargs.pop("fill", "#172c36"), **kwargs)

    def project(x, y, d, side):
        if side == 0:
            return 65 + 1.45*x, 102 + 1.45*(400-y)
        u, v = x-200, y-200
        return 1100 + 1.36*(.94*u+.342*v), 380 - 1.36*(.55*(-.342*u+.94*v)-.835*d*24)

    maximum = run["fleche_globale_mm"]
    palette = np.array([[29,63,99],[43,127,148],[122,191,169],[252,212,105],[224,99,53],[144,34,56]])
    stops = np.linspace(0, 1, len(palette))

    def colors(f):
        return np.stack([np.interp(f, stops, channel) for channel in palette.T], axis=-1).astype(int)

    face_colors = colors(down[tri].mean(axis=1)/maximum)
    for side in range(2):
        sx, sy = project(*xy.T, down, side)
        faces = np.stack([sx, sy], axis=1)[tri].round().astype(int).reshape(-1, 6)
        order = np.arange(len(tri)) if not side else np.argsort((-.342*xy[:, 0]+.94*xy[:, 1])[tri].mean(axis=1))[::-1]
        for i in order:
            draw.polygon(faces[i].tolist(), fill=tuple(face_colors[i]))
        for z in run["zones"]:
            x, y = z["position_fleche_mm"]
            u, v = project(x, 400-y, z["fleche_mm"], side)
            draw.ellipse((u-13, v-13, u+13, v+13), fill="#ffffff", outline="#102f3e", width=2)
            label((u, v), str(z["zone"]), 16, anchor="mm")
    x, y = run["centre_element_pic_global_mm"]
    u, v = project(x, 400-y, 0, 0)
    for width, color in [(7, "white"), (3, "#8f263b")]:
        draw.line((u-8, v-8, u+8, v+8), fill=color, width=width)
        draw.line((u-8, v+8, u+8, v-8), fill=color, width=width)
    label((770, 706), "×  Pic de contrainte du panneau (vue de dessus)", 18, fill="#8f263b")
    label((65, 20), "Bambou  /  Flexion sous son poids", 32)
    label((65, 69), "Vue de dessus  ·  repères aux maxima des sept zones", 18)
    label((770, 69), "Déformée 3D  ·  déplacement vertical amplifié ×24", 18)
    label((770, 620), "400 × 400 × 3 mm  ·  plaque couchée", 23)
    label((770, 660), "Appui simple sur le pourtour  ·  gravité vers le bas", 19)
    label((65, 708), "Descente réelle (mm)", 19)
    for i, rgb in enumerate(colors(np.linspace(0, 1, 460))):
        draw.line((65+i, 750, 65+i, 766), fill=tuple(rgb))
    for f in (0, .25, .5, .75, 1):
        label((65+459*f, 773), f"{f*maximum:.2f}".replace(".", ","), 17, anchor="mt")
    image.save(path)
