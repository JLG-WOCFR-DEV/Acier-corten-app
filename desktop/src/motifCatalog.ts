/** A row of catalog.json, as the engine publishes it. */
export type CatalogMotif = {
  id: string;
  version: number;
  title: string;
  summary: string;
  category: 'decorative' | 'technical';
  family: 'botanical' | 'geometric' | 'linear' | 'triptych' | 'reference';
  source: string;
  thumbnail: string;
  sourceSha256: string;
  thumbnailSha256: string;
  polarity: 'filled_is_metal';
  panels: number;
  panelWidthMm: number;
  panelHeightMm: number;
  provenance: { kind: string; reference: string };
  legacy?: { kind: 'preset' | 'trial'; id: string };
  expectedGeometry: 'not_checked' | 'checked_in_supported_scope' | 'review_required' | 'rejected';
  lookFor?: string;
  collection?: 'atelier' | 'examples';
  /** Stake panel planted in the ground: the project opens with this mounting in « Site et pose ». */
  mounting?: { supports: 'ground_stakes'; embedmentMm: number };
  reference?: {
    sourceSha256: string;
    panelWidthMm: number;
    panelHeightMm: number;
    panels: number;
    gapMm: number;
    thicknessMm: number;
    densityKgM3: number;
    metalAreaMm2: number;
    massKg: number;
    openAreaPercent: number;
    geometryStatus: string;
    dxfRoundtrip: boolean;
  };
};
/** What the interface reads: the build checks the rest and leaves it out. */
export type Motif = Omit<CatalogMotif, 'thumbnailSha256' | 'polarity' | 'provenance'>;
export type MotifCatalog = { schemaVersion: 1; kind: 'AcierCortenMotifCatalog'; entries: CatalogMotif[] };

const record = (v: unknown): v is Record<string, unknown> => !!v && typeof v === 'object' && !Array.isArray(v);
const text = (v: unknown): v is string => typeof v === 'string' && v.trim().length > 0;
const identifier = (v: unknown) => text(v) && /^[a-z][a-z0-9-]*$/.test(v);
const filename = (v: unknown) =>
  text(v) && /^[a-zA-Z0-9][a-zA-Z0-9._-]*\.(svg|dxf|png|jpg|jpeg)$/.test(v) && !v.includes('..');
const hash = (v: unknown) => text(v) && /^[0-9a-f]{64}$/.test(v);
const dimension = (v: unknown) => typeof v === 'number' && Number.isFinite(v) && v > 0;
const oneOf = (v: unknown, values: string[]) => typeof v === 'string' && values.includes(v);

export function validateCatalog(value: unknown): MotifCatalog {
  const fail = (reason: string): never => {
    throw new Error('Catalogue de motifs : ' + reason);
  };
  if (!record(value) || value.kind !== 'AcierCortenMotifCatalog' || value.schemaVersion !== 1)
    return fail('version ou objet non pris en charge');
  if (!Array.isArray(value.entries) || !value.entries.length) return fail('liste de motifs requise');
  const ids = new Set<string>(),
    aliases = new Set<string>();
  for (const row of value.entries) {
    if (!record(row) || !identifier(row.id) || ids.has(row.id as string))
      return fail('identifiant invalide ou dupliqué');
    ids.add(row.id as string);
    if (typeof row.version !== 'number' || !Number.isInteger(row.version) || row.version < 1)
      return fail('version du motif invalide');
    if (!text(row.title) || !text(row.summary)) return fail('titre et description requis');
    if (
      !oneOf(row.category, ['decorative', 'technical']) ||
      !oneOf(row.family, ['botanical', 'geometric', 'linear', 'triptych', 'reference'])
    )
      return fail('catégorie ou famille invalide');
    if (row.collection !== undefined && !oneOf(row.collection, ['atelier', 'examples']))
      return fail('collection invalide');
    if (row.polarity !== 'filled_is_metal') return fail('polarité non prise en charge');
    if (!oneOf(row.expectedGeometry, ['not_checked', 'checked_in_supported_scope', 'review_required', 'rejected']))
      return fail('statut géométrique invalide');
    if (typeof row.panels !== 'number' || ![1, 2, 3].includes(row.panels)) return fail('nombre de panneaux invalide');
    if (!dimension(row.panelWidthMm) || !dimension(row.panelHeightMm))
      return fail('dimensions finies positives requises');
    if (
      row.mounting !== undefined &&
      !(
        record(row.mounting) &&
        Object.keys(row.mounting).sort().join('|') === 'embedmentMm|supports' &&
        row.mounting.supports === 'ground_stakes' &&
        typeof row.mounting.embedmentMm === 'number' &&
        row.mounting.embedmentMm >= 50 &&
        row.mounting.embedmentMm <= 1000
      )
    )
      return fail('pose invalide');
    if (!filename(row.source) || !filename(row.thumbnail) || String(row.thumbnail).endsWith('.dxf'))
      return fail('nom de ressource invalide');
    if (!hash(row.sourceSha256) || !hash(row.thumbnailSha256)) return fail('empreinte SHA-256 requise');
    if (!record(row.provenance) || !text(row.provenance.kind) || !text(row.provenance.reference))
      return fail('provenance requise');
    if (row.reference !== undefined) {
      const ref = row.reference;
      if (!record(ref)) return fail('référence géométrique invalide');
      for (const key of ['sourceSha256', 'panelWidthMm', 'panelHeightMm', 'panels'])
        if (ref[key] !== row[key]) return fail('référence géométrique périmée');
      for (const key of ['gapMm', 'thicknessMm', 'densityKgM3', 'metalAreaMm2', 'massKg', 'openAreaPercent'])
        if (typeof ref[key] !== 'number' || !Number.isFinite(ref[key]) || (ref[key] as number) < 0)
          return fail('référence géométrique non finie');
      const area = ref.metalAreaMm2 as number,
        gross = (row.panelWidthMm as number) * (row.panelHeightMm as number) * (row.panels as number);
      const mass = area * (ref.thicknessMm as number) * (ref.densityKgM3 as number) * 1e-9;
      if (
        (ref.thicknessMm as number) <= 0 ||
        (ref.densityKgM3 as number) <= 0 ||
        ref.gapMm !== 30 ||
        area <= 0 ||
        area > gross
      )
        return fail('configuration de référence incohérente');
      if (
        Math.abs((ref.massKg as number) - mass) > mass * 1e-8 ||
        Math.abs((ref.openAreaPercent as number) - 100 * (1 - area / gross)) > 1e-8
      )
        return fail('métriques de référence incohérentes');
      if (ref.geometryStatus !== row.expectedGeometry || typeof ref.dxfRoundtrip !== 'boolean')
        return fail('statut de référence incohérent');
    }
    if (!('legacy' in row)) continue;
    if (!record(row.legacy) || !oneOf(row.legacy.kind, ['preset', 'trial']) || !identifier(row.legacy.id))
      return fail('alias historique invalide');
    const alias = row.legacy.kind + ':' + row.legacy.id;
    if (aliases.has(alias)) return fail('alias historique dupliqué');
    aliases.add(alias);
    if (row.legacy.kind === 'trial' && !text(row.lookFor)) return fail('description de l’essai requise');
  }
  return value as MotifCatalog;
}

type CompactMotif = Omit<Motif, 'thumbnail' | 'reference'> & {
  thumbnail?: string;
  reference?: Pick<
    NonNullable<Motif['reference']>,
    'thicknessMm' | 'densityKgM3' | 'metalAreaMm2' | 'massKg' | 'openAreaPercent' | 'dxfRoundtrip'
  >;
};
/** Drops what `validateCatalog` proved identical to another field, and what the interface never reads. */
export function compactCatalog(catalog: MotifCatalog): { entries: CompactMotif[] } {
  return {
    entries: catalog.entries.map(
      ({ thumbnailSha256: _hash, polarity: _polarity, provenance: _provenance, thumbnail, reference, ...row }) => ({
        ...row,
        ...(thumbnail !== row.source && { thumbnail }),
        ...(reference && {
          reference: {
            thicknessMm: reference.thicknessMm,
            densityKgM3: reference.densityKgM3,
            metalAreaMm2: reference.metalAreaMm2,
            massKg: reference.massKg,
            openAreaPercent: reference.openAreaPercent,
            dxfRoundtrip: reference.dxfRoundtrip,
          },
        }),
      }),
    ),
  };
}
export function expandCatalog(catalog: { entries: CompactMotif[] }): { entries: Motif[] } {
  return {
    entries: catalog.entries.map(({ reference, ...row }) => ({
      ...row,
      thumbnail: row.thumbnail ?? row.source,
      ...(reference && {
        reference: {
          ...reference,
          sourceSha256: row.sourceSha256,
          panelWidthMm: row.panelWidthMm,
          panelHeightMm: row.panelHeightMm,
          panels: row.panels,
          gapMm: 30,
          geometryStatus: row.expectedGeometry,
        },
      }),
    })),
  };
}

export function legacyEntries(catalog: { entries: Motif[] }, kind: 'preset' | 'trial') {
  return catalog.entries
    .filter((row) => row.legacy?.kind === kind)
    .map((row) => ({ ...row, catalogId: row.id, id: row.legacy!.id }));
}
