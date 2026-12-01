import type { CuttingFinding, CuttingSpec } from '../cuttingPrompt';

type PanelSize = Pick<CuttingSpec, 'width_mm' | 'height_mm'>;
type RepairPanel = PanelSize & Partial<Pick<CuttingSpec, 'border_mm' | 'protected_zones'>>;
type Bounds = [left: number, top: number, right: number, bottom: number];

export function maskImageSize(panel: PanelSize, minimumMm: number) {
  // Match the raster reader's limits and keep the original proportions to the nearest pixel.
  const scale = Math.min(
    4 / minimumMm,
    8192 / Math.max(panel.width_mm, panel.height_mm),
    4096 / Math.sqrt(panel.width_mm) / Math.sqrt(panel.height_mm),
  );
  const width = Math.max(1, Math.min(8192, Math.floor(panel.width_mm * scale)));
  const height = Math.max(1, Math.min(8192, Math.floor(panel.height_mm * scale), Math.floor(16_777_216 / width)));
  return { width, height, pixelsPerMinimum: Math.min(width / panel.width_mm, height / panel.height_mm) * minimumMm };
}

export function templateMetal(spec: PanelSize & Pick<CuttingSpec, 'protected_zones'>, border: number): Bounds[] {
  const { width_mm: w, height_mm: h } = spec;
  return [
    [0, 0, w, border],
    [0, h - border, w, h],
    [0, border, border, h - border],
    [w - border, border, w, h - border],
    ...(spec.protected_zones ?? []).map(([x, y, width, height]): Bounds => [x, y, x + width, y + height]),
  ];
}

export function repairAreas(findings: CuttingFinding[], panel: PanelSize, margin: number) {
  const { width_mm: w, height_mm: h } = panel;
  return findings.flatMap((finding, i) => {
    // The open-area check can point at an example region even though it measures the whole panel.
    if (finding.code === 'OPEN_AREA') return [];
    const zone = finding.code === 'PROTECTED_ZONE_CUT' ? finding.evidence.required_zone_mm : null;
    const reserved =
      Array.isArray(zone) && zone.length === 4 && zone.every(Number.isFinite) && zone[2] > 0 && zone[3] > 0;
    const cluster = reserved ? [zone[0], zone[1], zone[0] + zone[2], zone[1] + zone[3]] : finding.cluster_bounds_mm;
    const position = finding.position_mm;
    const box =
      cluster?.length === 4 &&
      cluster.every(Number.isFinite) &&
      cluster[2] >= cluster[0] &&
      cluster[3] >= cluster[1] &&
      cluster[0] >= 0 &&
      cluster[1] >= 0 &&
      cluster[2] <= w &&
      cluster[3] <= h
        ? cluster
        : null;
    const point =
      position?.length === 2 &&
      position.every(Number.isFinite) &&
      position[0] >= 0 &&
      position[1] >= 0 &&
      position[0] <= w &&
      position[1] <= h
        ? position
        : null;
    if (!box && !point) return [];
    const [x, y] = point ?? [(box![0] + box![2]) / 2, (box![1] + box![3]) / 2];
    if (box && reserved) {
      // Filling this rectangle also restores any missing metal where the reserve meets the frame.
      const bounds: Bounds = [box[0], box[1], box[2], box[3]];
      return [{ number: i + 1, finding, bounds, x, y, restoreReserved: true }];
    }
    const extent = (key: string) => {
      const value = finding.evidence[key];
      return typeof value === 'number' && Number.isFinite(value) && value > 0 ? value / 2 : 0;
    };
    const dx = extent('window_width_mm');
    const dy = extent('window_height_mm');
    const bounds: Bounds = [
      Math.max(0, Math.min(x - dx, box?.[0] ?? x) - margin),
      Math.max(0, Math.min(y - dy, box?.[1] ?? y) - margin),
      Math.min(w, Math.max(x + dx, box?.[2] ?? x) + margin),
      Math.min(h, Math.max(y + dy, box?.[3] ?? y) + margin),
    ];
    return [{ number: i + 1, finding, bounds, x, y, restoreReserved: false }];
  });
}

export type RepairArea = ReturnType<typeof repairAreas>[number];

export function buildImageRepairPrompt(panel: PanelSize, area: RepairArea) {
  const [left, top, right, bottom] = area.bounds.map((value) => Number(value.toFixed(2)));
  return [
    `Retouche le dessin noir et blanc joint du claustra de ${panel.width_mm} × ${panel.height_mm} mm.`,
    `Traite le repère n°${area.number} : ${area.finding.message}`,
    `Zone à modifier : X de ${left} à ${right} mm et Y de ${top} à ${bottom} mm, depuis le coin supérieur gauche.`,
    'Le PNG annoté indique la zone. Si un masque est joint, le blanc délimite la zone modifiable et le noir protège le reste du dessin.',
    area.restoreReserved
      ? 'Dans ce rectangle, ajoute du noir sur chaque pixel blanc jusqu’à obtenir un rectangle entièrement noir. Conserve tout le noir déjà présent et raccorde le rectangle au cadre là où ils se touchent. Laisse le reste de l’image intact.'
      : 'Préserve le motif, le cadre continu et les réserves de métal. Rattache au cadre tout métal conservé et préserve les pointes des feuilles.',
    'Renvoie le dessin entier aux mêmes proportions, en noir pur pour le métal et blanc pur pour les ouvertures, sans annotation ni marge.',
  ].join('\n');
}

function surface(panel: PanelSize, minimumMm: number, color: string) {
  const { width, height } = maskImageSize(panel, minimumMm);
  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = height;
  const context = canvas.getContext('2d');
  if (!context) throw Error('Création de l’image impossible.');
  context.fillStyle = color;
  context.fillRect(0, 0, width, height);
  const sx = width / panel.width_mm;
  const sy = height / panel.height_mm;
  function pixels([x0, y0, x1, y1]: Bounds): [number, number, number, number] {
    const left = Math.floor(x0 * sx);
    const top = Math.floor(y0 * sy);
    return [left, top, Math.ceil(x1 * sx) - left, Math.ceil(y1 * sy) - top];
  }
  return { canvas, context, sx, sy, pixels };
}

export function templatePng(spec: PanelSize & Pick<CuttingSpec, 'protected_zones'>, border: number, minimumMm: number) {
  const { canvas, context, pixels } = surface(spec, minimumMm, '#fff');
  context.fillStyle = '#000';
  for (const rect of templateMetal(spec, border)) context.fillRect(...pixels(rect));
  return canvas.toDataURL('image/png');
}

export async function repairPng(
  panel: RepairPanel,
  minimumMm: number,
  svg: string,
  area: RepairArea,
  kind: 'drawing' | 'annotated' | 'mask',
) {
  const { canvas, context, pixels, sx, sy } = surface(panel, minimumMm, kind === 'mask' ? '#000' : '#fff');
  const rectangle = pixels(area.bounds);
  if (kind === 'mask') {
    context.fillStyle = '#fff';
    context.fillRect(...rectangle);
    context.fillStyle = '#000';
    if (!area.restoreReserved) {
      for (const rect of templateMetal(panel, panel.border_mm ?? 0)) {
        if (rect[0] < rect[2] && rect[1] < rect[3]) context.fillRect(...pixels(rect));
      }
    }
  } else {
    const image = new Image();
    // Load the engine's normalized preview as an image, never as inline markup.
    image.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg);
    await image.decode();
    context.drawImage(image, 0, 0, canvas.width, canvas.height);
    if (kind === 'annotated') {
      const radius = Math.max(5, Math.round(Math.min(canvas.width, canvas.height) / 37));
      const x = Math.max(radius, Math.min(canvas.width - radius, area.x * sx));
      const y = Math.max(radius, Math.min(canvas.height - radius, area.y * sy));
      context.strokeStyle = context.fillStyle = '#b32229';
      context.lineWidth = Math.max(1, radius / 8);
      context.strokeRect(...rectangle);
      context.beginPath();
      context.arc(x, y, radius, 0, 2 * Math.PI);
      context.fill();
      context.fillStyle = '#fff';
      context.textAlign = 'center';
      context.textBaseline = 'middle';
      context.font = `bold ${radius}px sans-serif`;
      context.fillText(String(area.number), x, y, radius * 1.65);
    }
  }
  return canvas.toDataURL('image/png');
}
