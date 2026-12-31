import { useEffect, useRef, useState, type CSSProperties } from 'react';
import { ActionIcon, IconButton } from './ActionIcon';
import RasterPreviewControls from './RasterPreviewControls';
import IssueNotice from './IssueNotice';
import { operationIssue } from './actionableError';
import { createNativeWorkerTransport } from './services/nativeWorker';
import { createImportPreviewSession, exactPreviewJson } from './services/importPreview';
import type { WorkerTransport, WorkerData } from './workerSession';
import { svgImage } from './workbench/display';
import './importPreview.css';
import FindingMarkers from './FindingMarkers';
import { cuttingFindingTitle } from './cuttingFindings';
import RepairImages from './cutting/RepairImages';
import { findingMessage, findingSummary } from './journeyMessages';
import ImageReadings from './ImageReadings';
import { readingDoubtNotice } from './imageReading';
import { maskRepairNotice } from './maskRepair';
import { svgReadSummary, svgStrokeChoices, type SvgStrokes } from './svgStrokes';

type Data = Record<string, any>;
export default function ImportPreviewDialog({
  data,
  config,
  panel,
  setPanel,
  edit,
  busy,
  onClose,
  previewTransport,
  perform,
  onApplied,
  error,
  returnTo = 'motif',
  onFrame,
  frameDisabled,
}: {
  data: Data;
  config: Data;
  panel: number;
  setPanel: (panel: number) => void;
  edit: (section: string, key: string, value: number | boolean | string) => void;
  busy: boolean;
  onClose: () => void;
  previewTransport?: WorkerTransport;
  perform?: (payload: Data) => Promise<Data | undefined>;
  onApplied?: () => void;
  error?: string;
  returnTo?: 'motif' | 'cutting';
  onFrame?: () => void;
  frameDisabled?: boolean;
}) {
  const dialog = useRef<HTMLDialogElement>(null),
    opener = useRef<HTMLElement | null>(null);
  const session = useRef<ReturnType<typeof createImportPreviewSession> | null>(null);
  const applyButton = useRef<HTMLButtonElement>(null);
  const [result, setResult] = useState<{ identity: string; value: WorkerData } | null>(null);
  const [failure, setFailure] = useState<{ identity: string; error: unknown } | null>(null);
  const [layer, setLayer] = useState<'source_svg' | 'mask_svg' | 'contours_svg'>('contours_svg');
  const [zoom, setZoom] = useState(1);
  const [normalizeSvg, setNormalizeSvg] = useState(false);
  const [svgStrokes, setSvgStrokes] = useState<SvgStrokes>('refuse');
  const [prepared, setPrepared] = useState<{ key: string; value: Data } | null>(null);
  const [comparison, setComparison] = useState<'before' | 'after'>('after');
  const [selectedFinding, setSelectedFinding] = useState<Data | null>(null);
  const payload = {
    operation: 'preview_import',
    path: data.path,
    expected_updated_utc: data.project.updated_utc,
    expected_source_sha256: data.project.source.sha256,
    expected_revision: data.project.active_revision,
    settings: config.settings,
    raster: config.raster,
    panel,
  };
  const base = exactPreviewJson([
    data.path,
    data.project.updated_utc,
    data.project.source,
    data.project.active_revision,
    data.project.import_framing,
    config.mechanical,
  ]);
  const identity = exactPreviewJson([base, payload]);
  const strokes = normalizeSvg ? svgStrokes : 'refuse';
  const candidateKey = exactPreviewJson([base, config.settings, config.raster, normalizeSvg, strokes]);
  const candidateCurrent = useRef(candidateKey);
  candidateCurrent.current = candidateKey;
  const candidate = prepared?.key === candidateKey ? prepared.value : null;
  const checkedPanel = candidate?.[comparison === 'after' ? 'after_panels' : 'before_panels']?.find(
    (p: Data) => p.index === panel,
  );
  const checkedSettings = comparison === 'after' ? candidate?.settings : candidate?.before_settings;
  const imageSettings = checkedSettings ?? config.settings;
  const current = useRef({ identity, busy });
  current.current = { identity, busy };
  const visible = !busy && result?.identity === identity ? result.value : null;
  const repairNotice = maskRepairNotice(visible?.mask_repair, visible?.mm_per_pixel ?? 0);
  const doubtNotice = readingDoubtNotice(visible?.reading_doubt);
  const issue = !busy && failure?.identity === identity ? operationIssue(failure.error) : null;
  // The preview has already refused the values shown: its notice and the marked field say which.
  const refused = !candidate && issue?.code === 'schema';
  const raster = data.input_metadata?.format === 'raster';
  useEffect(() => {
    const node = dialog.current!;
    if (opener.current === null && document.activeElement instanceof HTMLElement)
      opener.current = document.activeElement;
    node.showModal();
    return () => {
      node.close();
      requestAnimationFrame(() => {
        if (!node.isConnected) opener.current?.focus();
      });
    };
  }, []);
  useEffect(() => {
    const mounted = createImportPreviewSession(
      previewTransport ?? createNativeWorkerTransport(),
      (value, error, request) => {
        if (request.identity !== current.current.identity || current.current.busy) return;
        if (value) {
          setResult({ identity: request.identity, value });
          setFailure(null);
        } else {
          setResult(null);
          setFailure({ identity: request.identity, error });
        }
      },
    );
    session.current = mounted;
    return () => {
      mounted.dispose();
      if (session.current === mounted) session.current = null;
    };
  }, [previewTransport]);
  useEffect(() => {
    session.current?.invalidate();
  }, [base, previewTransport]);
  useEffect(() => {
    if (busy) {
      setResult(null);
      setFailure(null);
    }
    session.current?.pause(busy || !!candidate);
  }, [busy, !!candidate, previewTransport]);
  useEffect(() => {
    session.current?.supersede();
    if (busy || candidate) return;
    const timer = window.setTimeout(() => session.current?.request({ identity, payload }), 200);
    return () => window.clearTimeout(timer);
  }, [identity, busy, !!candidate, previewTransport]);
  const selected = candidate ? checkedPanel?.preview_svg : (visible?.layers[layer] ?? visible?.layers.contours_svg);
  async function prepareCandidate() {
    if (!perform || busy) return;
    const key = candidateKey;
    setPrepared(null);
    setSelectedFinding(null);
    const value = await perform({
      operation: 'prepare_import_candidate',
      path: data.path,
      expected_updated_utc: data.project.updated_utc,
      expected_source_sha256: data.project.source.sha256,
      expected_revision: data.project.active_revision,
      settings: config.settings,
      mechanical: config.mechanical,
      raster: config.raster,
      normalize_svg: normalizeSvg,
      svg_strokes: strokes,
    });
    if (!value || candidateCurrent.current !== key) return;
    if (
      value.path !== data.path ||
      value.expected_updated_utc !== data.project.updated_utc ||
      value.expected_source_sha256 !== data.project.source.sha256 ||
      value.expected_revision !== data.project.active_revision ||
      exactPreviewJson([value.requested_settings, value.requested_mechanical, value.requested_raster]) !==
        exactPreviewJson([config.settings, config.mechanical, config.raster])
    )
      return;
    setPrepared({ key, value });
    setComparison('after');
    requestAnimationFrame(() => {
      if (candidateCurrent.current === key && dialog.current?.isConnected) applyButton.current?.focus();
    });
  }
  async function applyCandidate() {
    if (!perform || !candidate || busy) return;
    const value = await perform({
      operation: 'apply_import_candidate',
      path: candidate.path,
      candidate: candidate.id,
      candidate_sha256: candidate.sha256,
      expected_updated_utc: candidate.expected_updated_utc,
      expected_source_sha256: candidate.expected_source_sha256,
      expected_revision: candidate.expected_revision,
    });
    if (value?.project) onApplied?.();
  }
  return (
    <dialog
      ref={dialog}
      className="import-preview-dialog"
      aria-labelledby="import-preview-title"
      onCancel={(event) => {
        event.preventDefault();
        if (!busy) onClose();
      }}
    >
      <header>
        <h2 id="import-preview-title">{returnTo === 'cutting' ? 'Inspecter le motif' : 'Comparer le motif'}</h2>
        <IconButton icon="close" label="Fermer la comparaison" disabled={busy} onClick={onClose} />
      </header>
      <div className="import-preview-layout">
        <section className="import-preview-comparison">
          <div className="import-preview-tools">
            <div role="group" aria-label="Couche affichée" hidden={!!candidate}>
              {(
                [
                  ['source_svg', 'Source', 'import'],
                  ['mask_svg', 'Masque', 'border'],
                  ['contours_svg', 'Contours', 'check'],
                ] as const
              )
                .filter(([key]) => key !== 'mask_svg' || raster)
                .map(([key, label, icon]) => (
                  <button
                    key={key}
                    aria-pressed={layer === key}
                    className={layer === key ? 'selected' : ''}
                    onClick={() => setLayer(key)}
                  >
                    <ActionIcon name={icon} />
                    {label}
                  </button>
                ))}
            </div>
            <div role="group" aria-label="Zoom de comparaison">
              <IconButton
                icon="zoomOut"
                label="Réduire la comparaison"
                disabled={zoom <= 0.5}
                onClick={() => setZoom((v) => Math.max(0.5, v / 1.25))}
              />
              <output aria-label="Zoom de comparaison">{Math.round(zoom * 100)} %</output>
              <IconButton
                icon="zoomIn"
                label="Agrandir la comparaison"
                disabled={zoom >= 6}
                onClick={() => setZoom((v) => Math.min(6, v * 1.25))}
              />
              <IconButton icon="frame" label="Recentrer la comparaison" onClick={() => setZoom(1)} />
            </div>
          </div>
          {candidate && svgReadSummary(candidate.normalization?.svg_read) && (
            <p className="helper">Normalisation : {svgReadSummary(candidate.normalization?.svg_read)}.</p>
          )}
          {candidate && (
            <div role="group" aria-label="Avant et après" className="panel-tabs">
              {(['before', 'after'] as const).map((v) => (
                <button
                  key={v}
                  aria-pressed={comparison === v}
                  onClick={() => {
                    setComparison(v);
                    setSelectedFinding(null);
                  }}
                >
                  {v === 'before' ? 'Avant' : 'Après'}
                </button>
              ))}
            </div>
          )}
          <div role="group" aria-label="Panneau comparé" className="panel-tabs">
            {Array.from({ length: config.settings.panels }, (_, i) => (
              <button
                key={i}
                aria-pressed={panel === i + 1}
                className={panel === i + 1 ? 'selected' : ''}
                onClick={() => {
                  setPanel(i + 1);
                  setSelectedFinding(null);
                }}
              >
                Panneau {i + 1}
                {candidate && ` · ${candidate.after_panels[i]?.findings.length ?? 0}`}
              </button>
            ))}
          </div>
          <div className="import-preview-viewport" aria-busy={!candidate && !visible && !issue}>
            {selected ? (
              <div
                className="import-preview-image"
                style={
                  {
                    '--preview-zoom': zoom,
                    '--panel-aspect': imageSettings.panel_width_mm / imageSettings.panel_height_mm,
                  } as CSSProperties
                }
              >
                <img
                  src={svgImage(selected)}
                  alt={`${candidate ? (comparison === 'before' ? 'Avant' : 'Après') : layer === 'source_svg' ? 'Source' : layer === 'mask_svg' ? 'Masque' : 'Contours'} du panneau ${panel}`}
                />
                {checkedPanel && checkedSettings && (
                  <svg
                    className="import-defect-map"
                    viewBox={`0 0 ${checkedSettings.panel_width_mm} ${checkedSettings.panel_height_mm}`}
                    aria-label="Carte des observations"
                  >
                    <FindingMarkers
                      findings={checkedPanel.findings}
                      width={checkedSettings.panel_width_mm}
                      height={checkedSettings.panel_height_mm}
                      zoom={zoom}
                      selected={selectedFinding}
                      onSelect={setSelectedFinding}
                    />
                  </svg>
                )}
              </div>
            ) : (
              <div role="status">
                {candidate && comparison === 'before'
                  ? candidate.before_panels.length
                    ? 'Ce panneau n’existait pas dans la version précédente.'
                    : 'Original conservé · aucune révision précédente.'
                  : busy
                    ? 'Comparaison en attente…'
                    : issue
                      ? 'Aperçu indisponible.'
                      : 'Préparation de la comparaison…'}
              </div>
            )}
          </div>
          {doubtNotice && (
            <p className="import-reading-doubt" role="alert">
              {doubtNotice}
            </p>
          )}
          {repairNotice && (
            <p className="helper" role="note">
              {repairNotice}
            </p>
          )}
          {visible && !candidate && (
            <p className="helper">
              {visible.settings.panel_width_mm} × {visible.settings.panel_height_mm} mm · Aperçu non appliqué
            </p>
          )}
          {!candidate && issue && <IssueNotice alert issue={issue} />}
          {candidate && (
            <p className="helper">
              {candidate.after_panels.length}{' '}
              {candidate.after_panels.length === 1 ? 'panneau contrôlé' : 'panneaux contrôlés'} · Modifications non
              appliquées
            </p>
          )}
          {checkedPanel && (
            <section aria-label="Observations du panneau" className="import-defect-list">
              {checkedPanel.findings.map((f: Data, i: number) => (
                <button key={i} aria-pressed={selectedFinding === f} onClick={() => setSelectedFinding(f)}>
                  <ActionIcon name={f.severity === 'error' ? 'search' : 'check'} />
                  {i + 1}. {cuttingFindingTitle(f.code)} · {f.position_mm ? 'Localisé' : 'Global'}
                </button>
              ))}
              {!checkedPanel.findings.length && (
                <p role="status">{checkedPanel.verdict?.label ?? 'Aucune observation, seuils provisoires'}</p>
              )}
              {selectedFinding && checkedPanel.findings.includes(selectedFinding) && (
                <p role="status">
                  {selectedFinding.evidence?.source_mm_per_pixel
                    ? findingSummary(selectedFinding)
                    : findingMessage(selectedFinding.code).next}
                </p>
              )}
              {raster && checkedSettings && checkedPanel.preview_svg && (
                <RepairImages
                  panel={{
                    width_mm: checkedSettings.panel_width_mm,
                    height_mm: checkedSettings.panel_height_mm,
                    bridge_mm: checkedSettings.ligament_alert_mm,
                    hole_mm: checkedSettings.hole_alert_mm,
                  }}
                  svg={checkedPanel.preview_svg}
                  findings={checkedPanel.findings}
                  disabled={busy}
                />
              )}
            </section>
          )}
          {error && !refused && <IssueNotice alert issue={operationIssue(error)} />}
        </section>
        {raster && (
          <fieldset disabled={busy} className="import-preview-controls" aria-label="Réglages du motif">
            <ImageReadings
              path={data.path}
              sourceSha256={data.project.source.sha256}
              settings={config.settings}
              raster={config.raster}
              identity={base}
              transport={previewTransport}
              choose={(reading) => {
                edit('raster', 'reading', reading.reading);
                edit('raster', 'threshold', reading.threshold);
                edit('raster', 'invert', reading.invert);
              }}
            />
            <RasterPreviewControls
              raster={config.raster}
              tolerance={config.settings.tolerance_mm}
              edit={(key, value) => edit('raster', key, value)}
            />
          </fieldset>
        )}
        {!raster && perform && (
          <fieldset disabled={busy} className="import-preview-controls">
            <label className="check">
              <input type="checkbox" checked={normalizeSvg} onChange={(e) => setNormalizeSvg(e.target.checked)} />
              Normaliser le SVG
            </label>
            <p className="helper">Dimensions physiques requises. L’original reste conservé.</p>
            <label>
              Traits plus épais que la tolérance
              <select
                value={svgStrokes}
                disabled={!normalizeSvg}
                onChange={(e) => setSvgStrokes(e.target.value as SvgStrokes)}
              >
                {svgStrokeChoices.map((choice) => (
                  <option key={choice.value} value={choice.value}>
                    {choice.label}
                  </option>
                ))}
              </select>
            </label>
            {issue?.code === 'svg_thick_stroke' && (
              <p className="helper">
                Ce SVG contient des traits épais : cochez « Normaliser le SVG », choisissez « Convertir en métal » ou «
                Ignorer », puis contrôlez tous les panneaux.
              </p>
            )}
          </fieldset>
        )}
      </div>
      <footer>
        {onFrame && (
          <button disabled={busy || frameDisabled} onClick={onFrame}>
            <ActionIcon name="crop" />
            Cadrer l’image
          </button>
        )}
        <button disabled={busy} onClick={onClose}>
          {returnTo === 'cutting' ? 'Revenir à la découpe' : 'Revenir au motif'}
        </button>
        {perform && (
          <button disabled={busy || refused} onClick={() => void prepareCandidate()}>
            <ActionIcon name="check" />
            Contrôler tous les panneaux
          </button>
        )}
        {perform && (
          <button
            ref={applyButton}
            className="primary"
            disabled={busy || !candidate}
            onClick={() => void applyCandidate()}
          >
            <ActionIcon name="check" />
            Appliquer au projet
          </button>
        )}
      </footer>
    </dialog>
  );
}
