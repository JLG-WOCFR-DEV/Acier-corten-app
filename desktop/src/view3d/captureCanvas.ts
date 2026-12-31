import { downloadImage } from '../services/browserFiles';
import { captureLayout, inspectionFilename, inspectionRecord, wrapLines, type Axis } from '../inspection';
import type { ViewData } from '../plateGeometry';
import { appearanceCaption, materialPreset, presetCaption, type MaterialAppearance } from '../materialAppearance';
import { sunCaption, type SunSetting } from './sun';
import { fmt } from './View3DStats';

export type CaptureInput = {
  source: HTMLCanvasElement;
  data: ViewData;
  unsaved: boolean;
  projection: 'perspective' | 'orthographic';
  scale: number;
  reference: boolean;
  showLoads: boolean;
  clipAxis: Axis;
  clipPositionMm: number;
  field: string;
  yieldAllowed: boolean;
  metalVisible: boolean;
  shownMax: number;
  physicalMax: number;
  stressSqrt?: boolean;
  appearance: MaterialAppearance;
  renderedAppearance: MaterialAppearance;
  sun: SunSetting;
  /** The sun lights the scene and casts its shadow. */
  sunlit: boolean;
  /** What a situation view shows and does not say, one line each. */
  situation?: string[];
};

export async function capturePlateCanvas(input: CaptureInput): Promise<void> {
  const {
    source,
    data,
    unsaved,
    projection,
    scale,
    reference,
    showLoads,
    clipAxis,
    clipPositionMm,
    field,
    yieldAllowed,
    metalVisible,
    shownMax,
    physicalMax,
    stressSqrt,
    appearance,
    renderedAppearance,
    sun,
    sunlit,
    situation,
  } = input;
  const record =
    data.kind === 'geometry'
      ? {
          lines: [
            `Aperçu du panneau ${data.panel} · ${fmt(data.width_mm)} × ${fmt(data.height_mm)} mm · épaisseur ${fmt(data.thickness_mm)} mm`,
            `Révision ${data.revision_id ?? 'non renseignée'} · ${data.current && !unsaved ? 'configuration courante' : 'ancienne configuration'}`,
            `Masse du métal ${fmt(data.mass_kg)} kg · poids de référence ${fmt(data.weight_N)} N`,
            'Géométrie non déformée ; dimensions et ajours conservés. Aucune carte de contraintes.',
            `Projection ${projection === 'orthographic' ? 'orthographique' : 'perspective'} · ${situation ? 'vue en situation' : 'unités mm'}`,
            'Finitions et patine indicatives, à confirmer avec l’atelier.' +
              (situation ? '' : ' Cadre et fixations non représentés.') +
              (!situation && renderedAppearance.scene === 'garden'
                ? Math.max(data.width_mm, data.height_mm) >= 400
                  ? ' Jardin, personne de 1,75 m et poteaux illustratifs.'
                  : ' Jardin et socle de 1 m illustratifs.'
                : ''),
          ],
          legend: null,
        }
      : inspectionRecord(
          { ...data, current: data.current && !unsaved },
          {
            projection,
            scale,
            reference,
            showLoads,
            clipAxis,
            clipPositionMm,
            field: metalVisible ? 'metal' : field === 'yield' && !yieldAllowed ? 'stress' : field,
            shownMax,
            physicalMax,
            stressSqrt,
          },
        );
  if (situation) record.lines.push(...situation);
  if (sunlit) record.lines.push(sunCaption(sun));
  record.lines.push(
    metalVisible
      ? appearanceCaption(renderedAppearance, !!situation)
      : 'Chants : ' + presetCaption(materialPreset(appearance.preset)) + ' · studio neutre',
    'Apparence seule : propriétés du projet et fichiers de découpe inchangés.',
  );
  const out = document.createElement('canvas'),
    ctx = out.getContext('2d'),
    font = '14px sans-serif';
  if (!ctx) return;
  ctx.font = font;
  const lines = wrapLines(record.lines, source.width - 32, (text) => ctx.measureText(text).width),
    layout = captureLayout(source.width, source.height, lines.length);
  // Sizing the canvas resets its context.
  out.width = layout.viewWidth;
  out.height = layout.totalHeight;
  ctx.fillStyle = '#fffefb';
  ctx.fillRect(0, 0, out.width, out.height);
  ctx.drawImage(source, 0, 0);
  ctx.fillStyle = '#f6f3ec';
  ctx.fillRect(0, source.height, out.width, layout.footerHeight);
  ctx.fillStyle = '#3e342c';
  ctx.font = font;
  lines.forEach((line, index) =>
    ctx.fillText(line, 16, source.height + layout.textTop + 14 + index * layout.lineHeight, out.width - 32),
  );
  if (!metalVisible && record.legend) {
    const gradient = ctx.createLinearGradient(16, 0, out.width - 16, 0);
    record.legend.stops.forEach((color, index) =>
      gradient.addColorStop(index / Math.max(1, record.legend.stops.length - 1), color),
    );
    const legendY = source.height + layout.legendTop;
    ctx.fillStyle = gradient;
    ctx.fillRect(16, legendY, out.width - 32, 12);
    ctx.fillStyle = '#3e342c';
    ctx.font = '12px sans-serif';
    ctx.textAlign = 'left';
    ctx.fillText(record.legend.labels[0], 16, source.height + layout.labelBaseline);
    ctx.textAlign = 'center';
    ctx.fillText(record.legend.title, out.width / 2, source.height + layout.labelBaseline);
    ctx.textAlign = 'right';
    ctx.fillText(record.legend.labels.at(-1) ?? '', out.width - 16, source.height + layout.labelBaseline);
  }
  await downloadImage(out.toDataURL('image/png'), inspectionFilename(data));
}
