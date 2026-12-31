import { errorMessage } from './actionableError';
import { preferencesStorage } from './services/preferencesStore';
import {
  lazy,
  Suspense,
  useEffect,
  useId,
  useMemo,
  useRef,
  useState,
  type CSSProperties,
  type Dispatch,
  type SetStateAction,
} from 'react';
import {
  parseGraphicsQuality,
  readGraphicsQuality,
  resolveGraphicsQuality,
  subscribeGraphicsQuality,
  writeGraphicsQuality,
  type GraphicsQualityMode,
} from './view3d/graphicsQuality';
import {
  createSceneController,
  type SharedCamera,
  type SceneInput,
  type SceneFinding as Finding,
} from './view3d/sceneController';
export type { SharedCamera } from './view3d/sceneController';
import { type ViewData, legendGradient, ratioGradient } from './plateGeometry';
import { type Axis, clipSpecification, deformedBounds, parseViewPreference } from './inspection';
import { amplificationCaption } from './view3dChrome';
import { parseSun, serializeSun, sunKey, type SunSetting } from './view3d/sun';
import {
  parseSituation,
  serializeSituation,
  situationCaption,
  situationKey,
  situationNotes,
  type SitePhoto,
  type SituationSetting,
} from './situation';
import type { SituatedProject } from './situatedProject';
import { keepSituation, situationSession } from './view3d/sitePhoto';
import { canWiden, useWideView } from './view3d/useWideView';
import { View3DScope } from './view3d/View3DScope';
import {
  appearanceKey,
  appearanceCaption,
  defaultAppearance,
  exposes,
  materialPreset,
  parseAppearance,
  projectAppearance,
  serializeAppearance,
  type MaterialAppearance,
} from './materialAppearance';
import './view3d.css';
const AppearancePanel = lazy(() =>
  import('./view3d/AppearancePanel').then((module) => ({ default: module.AppearancePanel })),
);
const SituationPanel = lazy(() =>
  import('./view3d/SituationPanel').then((module) => ({ default: module.SituationPanel })),
);
import { OrientationControls } from './view3d/OrientationControls';
import { View3DStats, fmt } from './view3d/View3DStats';
import { ProbeFields } from './view3d/ProbeFields';
import { sceneDescription } from './view3d/sceneDescription';
const DeflectionPanel = lazy(() => import('./view3d/DeflectionPanel'));
const WorkshopBending = lazy(() => import('./WorkshopBending'));
import type { BendingProject } from './bendingDossier';

/** What two compared views show in common, beside their camera, their field and its scale. */
export type SharedView = {
  projection?: 'perspective' | 'orthographic';
  clip?: number;
  clipAxis?: Axis;
  sun?: SunSetting;
  appearance?: MaterialAppearance;
  loads?: boolean;
  wire?: boolean;
  reference?: boolean;
};

type Props = {
  /** Offers the situation view, for a panel of a project. */
  situated?: SituatedProject;
  bendingProject?: BendingProject;
  data: ViewData;
  unsaved: boolean;
  materialName?: string;
  /** Grade of the project, which proposes the material shown. */
  materialGrade?: string | null;
  showContextWarning?: boolean;
  colorMaximum?: number | null;
  deflectionMaximum?: number;
  amplification?: number;
  onAmplification?: (value: number) => void;
  fieldValue?: string;
  onField?: (value: string) => void;
  camera?: SharedCamera | null;
  onCamera?: (pose: {
    position: [number, number, number];
    target: [number, number, number];
    up: [number, number, number];
  }) => void;
  viewId?: string;
  /** Settings held by the page for several views, instead of by this one. */
  shared?: SharedView;
  onShared?: (change: SharedView) => void;
  yieldComparison?: boolean;
  onExit?: () => void;
  startTextured?: boolean;
  initialField?: 'stress' | 'deflection';
  initialView?: 'front' | 'iso' | 'flat';
  onWebglUnavailable?: () => void;
  /** Report findings drawn as numbered discs, as on the 2D drawing; a tap on one selects it. */
  findings?: readonly Finding[];
  selectedFinding?: Finding | null;
  onSelectFinding?: (finding: Finding) => void;
};
/** Under the view, for the pointer; the keys take its place while the view has the keyboard. */
const POINTER_HINT = (
  <>
    <span className="pointer-hint">Glisser : tourner · molette : zoomer · clic : sonde persistante</span>
    <span className="keys-hint" aria-hidden="true">
      Flèches : tourner · + et − : zoomer · 0 : recadrer · Entrée : sonder au centre
    </span>
  </>
);
const storedView = () => {
  try {
    return parseViewPreference(preferencesStorage.getItem('oxypanel.view3d'));
  } catch {
    return parseViewPreference(null);
  }
};

const storedSun = () => {
  try {
    return parseSun(preferencesStorage.getItem(sunKey));
  } catch {
    return parseSun(null);
  }
};

const storedSituation = () => {
  try {
    return parseSituation(preferencesStorage.getItem(situationKey));
  } catch {
    return parseSituation(null);
  }
};

const storedAppearance = () => {
  try {
    return parseAppearance(preferencesStorage.getItem(appearanceKey));
  } catch {
    return { ...defaultAppearance };
  }
};

export default function Plate3D({
  situated,
  bendingProject,
  data,
  unsaved,
  materialName = '',
  materialGrade,
  showContextWarning = true,
  colorMaximum = null,
  deflectionMaximum,
  amplification,
  onAmplification,
  fieldValue,
  onField,
  camera,
  onCamera,
  viewId = 'solo',
  shared,
  onShared,
  yieldComparison = true,
  onExit,
  initialView,
  initialField,
  startTextured = false,
  onWebglUnavailable,
  findings,
  selectedFinding,
  onSelectFinding,
}: Props) {
  const host = useRef<HTMLDivElement>(null);
  const described = useId();
  const section = useRef<HTMLElement>(null);
  const [wideAsked, setWide] = useState(false);
  const scene = useRef<ReturnType<typeof createSceneController>>(undefined);
  const preference = useRef({ ...storedView(), ...(initialView ? { view: initialView } : {}) });
  const [aimed, setAimed] = useState<typeof preference.current.view | null>(preference.current.view);
  const linked = <K extends keyof SharedView, V extends NonNullable<SharedView[K]>>(
    key: K,
    [own, setOwn]: [V, Dispatch<SetStateAction<V>>],
  ): [V, Dispatch<SetStateAction<V>>] => {
    if (!onShared) return [own, setOwn];
    const value = (shared?.[key] ?? own) as V;
    return [value, (next) => onShared({ [key]: typeof next === 'function' ? next(value) : next })];
  };
  const [choice, setAppearance] = linked('appearance', useState<MaterialAppearance>(storedAppearance));
  const appearance = useMemo(() => projectAppearance(choice, materialGrade), [choice, materialGrade]);
  const [bendingOpen, setBendingOpen] = useState(false);
  // The stage still on the plate while the next one is composed: the caption and the capture name what is shown.
  const [worn, setComposing] = useState<MaterialAppearance>();
  const [findingsShown, setFindingsShown] = useState(true);
  const [captureError, setCaptureError] = useState('');
  const [sun, setSun] = linked('sun', useState<SunSetting>(storedSun));
  const session = situated && situationSession(situated.key);
  const [situationOpen, setSituationOpen] = useState(session?.open ?? false),
    [photo, setPhoto] = useState<SitePhoto | undefined>(session?.photo),
    [place, setPlace] = useState<SituationSetting>(() => ({
      ...storedSituation(),
      shadow: session?.shadow ?? false,
    })),
    [standing, setStanding] = useState(true);
  const [quality, setQuality] = useState<GraphicsQualityMode>(readGraphicsQuality),
    [gpuVersion, setGpuVersion] = useState(0);
  const resolvedQuality = resolveGraphicsQuality(quality);
  useEffect(() => subscribeGraphicsQuality(setQuality), []);
  const [debug, setDebug] = useState(!startTextured);
  const switchable = data.kind === 'result' && !onField && fieldValue === undefined;
  const textured = switchable && !debug;
  const [loadsEnabled, setShowLoads] = linked('loads', useState(true));
  const showLoads = !textured && loadsEnabled;
  const [wireEnabled, setWire] = linked('wire', useState(false)),
    [fieldState, setFieldState] = useState<string>(initialField ?? 'stress'),
    [scaleState, setScaleState] = useState(0),
    [hover, setHover] = useState(''),
    [failure, setFailure] = useState(''),
    [projection, setProjection] = linked(
      'projection',
      useState<'perspective' | 'orthographic'>(preference.current.projection),
    ),
    [clipSetting, setClip] = linked('clip', useState(1)),
    [clipAxis, setClipAxis] = linked('clipAxis', useState<Axis>('z')),
    [referenceEnabled, setReference] = linked('reference', useState(false)),
    [probe, setProbe] = useState(''),
    [stressSqrt, setStressSqrt] = useState(false),
    [stressCap, setStressCap] = useState<'1' | '0.5' | '0.25'>('1');
  const wire = !textured && wireEnabled;
  const reference = !textured && referenceEnabled;
  const clip = textured ? 1 : clipSetting;
  const requestedField = textured ? 'metal' : (fieldValue ?? fieldState);
  const field = requestedField === 'deflection' && !data.peak_normal ? 'stress' : requestedField,
    scale = textured ? 0 : (amplification ?? scaleState);
  const setField = (value: string) => {
    if (onField) onField(value);
    else setFieldState(value);
  };
  const setScale = (value: number) => {
    if (onAmplification) onAmplification(value);
    else setScaleState(value);
  };
  const metalVisible = data.kind === 'geometry' || field === 'metal';
  const shownAppearance = worn ? { ...worn, scene: appearance.scene } : appearance;
  const renderedAppearance = { ...appearance, scene: metalVisible ? appearance.scene : 'studio' };
  const yieldAllowed = yieldComparison && data.model_assessment?.yield.ratio != null;
  const inSite = !!situated && situationOpen && metalVisible;
  const situation = inSite ? { setting: place, site: situated.site, photo } : undefined;
  const wide = wideAsked && inSite;
  useWideView(section, wide, () => setWide(false));
  // A situation is what an eye sees: always in perspective.
  const shownProjection = inSite ? 'perspective' : projection;
  const deflection = field === 'deflection' && !!data.peak_normal;
  const shownFieldEarly = field === 'yield' && !yieldAllowed ? 'stress' : field;
  const physicalMax = deflection ? Math.abs(data.peak_normal!.signed_mm) : (data.stress?.max_MPa ?? 0);
  const stressScaleMax = colorMaximum != null ? colorMaximum : physicalMax * Number(stressCap);
  const shownMax = deflection ? (deflectionMaximum ?? physicalMax) : stressScaleMax;
  const useSqrt = shownFieldEarly === 'stress' && stressSqrt;
  const saturated = shownFieldEarly === 'stress' && shownMax > 0 && physicalMax > shownMax * (1 + 1e-6);
  const input: SceneInput = {
    data,
    field: shownFieldEarly,
    scale,
    colorMaximum: shownFieldEarly === 'stress' ? stressScaleMax : colorMaximum,
    deflectionMaximum,
    stressSqrt: useSqrt,
    clip,
    clipAxis,
    onSelectFinding,
    scene: inSite ? 'site' : metalVisible ? appearance.scene : 'studio',
    situation,
    appearance,
    sun,
    projection: shownProjection,
    quality,
    onCamera,
    onWebglUnavailable,
  };
  const latest = useRef(input);
  latest.current = input;
  useEffect(() => {
    if (amplification === undefined) setScaleState(0);
    setHover('');
  }, [data, amplification]);
  useEffect(() => {
    setProbe('');
    setHover('');
    scene.current?.resetProbe();
  }, [data, clip, clipAxis]);
  // A kept reading holds true millimetres: amplifying the view does not change them.
  useEffect(() => {
    setHover('');
    scene.current?.resetProbe();
  }, [scale]);
  useEffect(() => {
    const controller = createSceneController(host.current!, preference.current.view, () => latest.current, {
      setFailure,
      setHover,
      setProbe,
      setAimed,
      setComposing,
      setStanding,
      onGpuDetected: () => setGpuVersion((n) => n + 1),
    });
    scene.current = controller;
    host.current!.querySelector('canvas')?.setAttribute('aria-describedby', described);
    return () => {
      controller?.dispose();
      scene.current = undefined;
    };
  }, []);
  useEffect(() => scene.current?.observeTheme(), []);
  useEffect(() => scene.current?.applyQuality(), [quality, gpuVersion]);
  useEffect(() => scene.current?.rebuild(), [data]);
  useEffect(() => scene.current?.showWire(wire), [data, wire]);
  useEffect(() => scene.current?.showReference(data, reference), [data, reference]);
  useEffect(() => scene.current?.showLoads(data, showLoads), [data, showLoads]);
  useEffect(() => scene.current?.setAppearance(appearance), [appearance]);
  useEffect(() => scene.current?.paintField(), [field, stressScaleMax, deflectionMaximum, yieldAllowed, useSqrt]);
  useEffect(() => scene.current?.frame(), [scale]);
  useEffect(
    () => scene.current?.markFindings(data, findingsShown && !inSite ? findings : undefined, selectedFinding, scale),
    [data, findings, findingsShown, inSite, selectedFinding, scale],
  );
  useEffect(() => scene.current?.setClip(), [clip, clipAxis, data, scale]);
  useEffect(() => scene.current?.setProjection(shownProjection), [shownProjection]);
  const situationState = inSite && JSON.stringify([place, situated.site]);
  useEffect(() => scene.current?.setSituation(), [situationState, photo]);
  useEffect(() => {
    if (situated) keepSituation(situated.key, { open: situationOpen, shadow: place.shadow, photo });
  }, [situated?.key, situationOpen, place.shadow, photo]);
  useEffect(() => {
    try {
      preferencesStorage.setItem(situationKey, serializeSituation(place));
    } catch {
      /* L’aperçu reste utilisable sans stockage local. */
    }
  }, [place]);
  useEffect(() => scene.current?.syncCamera(camera, viewId), [camera, viewId]);
  useEffect(() => {
    try {
      preferencesStorage.setItem(sunKey, serializeSun(sun));
    } catch {
      /* L’aperçu reste utilisable sans stockage local. */
    }
    scene.current?.aimSun();
  }, [sun]);
  useEffect(() => {
    try {
      preferencesStorage.setItem(appearanceKey, serializeAppearance(choice));
    } catch {
      /* L’aperçu reste utilisable sans stockage local. */
    }
  }, [choice]);
  const spec = clipSpecification(deformedBounds(data, scale), clipAxis, clip);
  const notes = inSite ? situationNotes(place, situated.site, { photo, standing, panels: situated.panels }) : [];
  function capture() {
    const source = scene.current?.capture();
    if (!source) return;
    void import('./view3d/captureCanvas')
      .then(({ capturePlateCanvas }) =>
        capturePlateCanvas({
          source,
          data,
          unsaved,
          projection: shownProjection,
          scale,
          reference,
          showLoads,
          clipAxis,
          clipPositionMm: spec.position_mm,
          field,
          yieldAllowed,
          metalVisible,
          shownMax,
          physicalMax,
          stressSqrt: useSqrt,
          appearance: shownAppearance,
          renderedAppearance: { ...shownAppearance, scene: renderedAppearance.scene },
          sun,
          situation: inSite ? notes.map((note) => note.text) : undefined,
          sunlit: inSite ? place.shadow : renderedAppearance.scene === 'garden',
        }),
      )
      .then(() => setCaptureError(''))
      .catch((error) => setCaptureError(errorMessage(error)));
  }
  const shownField =
    field === 'yield' && !yieldAllowed
      ? 'stress'
      : deflection
        ? 'deflection'
        : field === 'metal'
          ? 'metal'
          : field === 'yield'
            ? 'yield'
            : 'stress';
  return (
    <section
      ref={section}
      className="view3d"
      aria-label="Vue 3D de la tôle"
      data-view3d="f09"
      data-material-preview={appearance.preset}
      data-exposure={exposes(materialPreset(appearance.preset)) ? appearance.exposure : undefined}
      data-presentation={input.scene}
      data-wide={wide || undefined}
    >
      {captureError && <p role="alert">{captureError}</p>}
      <div className="view3d-header">
        <View3DStats data={data} />
        <View3DScope
          data={data}
          field={shownField}
          commonScale={deflection ? deflectionMaximum != null : colorMaximum != null}
        />
      </div>
      {showContextWarning && (!data.current || unsaved) && (
        <p className="view3d-warning">
          Version enregistrée antérieure aux réglages actuels. La forme, la masse et les contraintes affichées
          appartiennent à cette version.
        </p>
      )}
      <div className="view3d-controls">
        {switchable && (
          <div role="group" aria-label="Mode de la vue 3D">
            <button type="button" aria-pressed={textured} onClick={() => setDebug(false)}>
              3D texturée
            </button>
            <button type="button" aria-pressed={!textured} onClick={() => setDebug(true)}>
              Debug mécanique
            </button>
          </div>
        )}
        <OrientationControls
          aimed={aimed}
          disabled={!!failure || !!situation?.photo}
          projection={shownProjection}
          perspectiveOnly={inSite}
          onAim={(view) => scene.current?.camera(view)}
          onToggleProjection={() =>
            setProjection((value) => (value === 'perspective' ? 'orthographic' : 'perspective'))
          }
          onZoom={(factor) => scene.current?.zoom(factor)}
        />
        <div role="group" aria-label="Qualité graphique 3D">
          <label>
            Qualité 3D{' '}
            <select
              disabled={!!failure}
              aria-label="Qualité graphique 3D"
              value={quality}
              onChange={(e) => setQuality(writeGraphicsQuality(parseGraphicsQuality(e.target.value)))}
            >
              <option value="auto">Auto ({resolvedQuality === 'leger' ? 'léger' : 'standard'})</option>
              <option value="leger">Léger</option>
              <option value="standard">Standard</option>
            </select>
          </label>
        </div>
        {situated && (
          <button
            type="button"
            disabled={!!failure || !metalVisible}
            aria-pressed={inSite}
            title={
              metalVisible
                ? 'Le panneau vu à hauteur des yeux, avec son sol et ses appuis'
                : 'Affichez le métal pour voir le panneau en situation'
            }
            onClick={() => setSituationOpen((open) => !open)}
          >
            En situation
          </button>
        )}
        {inSite && canWiden && (
          <button
            type="button"
            disabled={!!failure && !wide}
            aria-pressed={wide}
            title={wide ? 'Revenir à la page (Échap)' : 'La vue sur toute la fenêtre'}
            onClick={() => setWide(!wide)}
          >
            {wide ? 'Quitter la grande vue' : 'Grande vue'}
          </button>
        )}
        {!!findings?.length && !inSite && (
          <button
            type="button"
            disabled={!!failure}
            aria-pressed={findingsShown}
            title="Les numéros des constats sur la vue 3D"
            onClick={() => setFindingsShown((shown) => !shown)}
          >
            Repères
          </button>
        )}
      </div>
      <details className="view3d-advanced">
        <summary>Réglages experts</summary>
        <div className="view3d-controls">
          {data.kind === 'result' && !textured && (
            <div
              role="group"
              aria-label="Déplacement affiché"
              className="deformation-controls"
              data-amplification={scale}
            >
              <label>
                Amplification du déplacement{' '}
                <input
                  disabled={!!failure}
                  aria-label="Amplification des déplacements"
                  type="number"
                  min={0}
                  max={1000}
                  step={1}
                  value={scale}
                  onChange={(e) => setScale(Math.min(1000, Math.max(0, Number(e.target.value) || 0)))}
                />
              </label>
              <span className="deformation-note">multiplie le déplacement affiché, pas l’épaisseur</span>
              <button
                type="button"
                disabled={!!failure || !probe}
                onClick={() => {
                  setProbe('');
                  setHover('');
                }}
              >
                Effacer la sonde
              </button>
            </div>
          )}
          {data.kind === 'result' && !textured && data.positions_mm && (
            <ProbeFields key={data.run_id ?? data.panel} data={data} disabled={!!failure} onProbe={setProbe} />
          )}
          {data.kind === 'result' && !textured && (
            <div role="group" aria-label="Champ affiché">
              <label>
                Affichage{' '}
                <select
                  disabled={!!failure}
                  aria-label="Champ 3D"
                  value={shownField}
                  onChange={(e) => setField(e.target.value)}
                >
                  {data.peak_normal && (!onField || deflectionMaximum != null) && (
                    <option value="deflection">Flèche normale · mm</option>
                  )}
                  <option value="stress">Contraintes · von Mises</option>
                  <option value="yield" disabled={!yieldAllowed}>
                    Rapport à la limite élastique
                  </option>
                  <option value="metal">Métal texturé</option>
                </select>
              </label>
              {shownField === 'stress' && (
                <>
                  <label>
                    <input
                      disabled={!!failure}
                      type="checkbox"
                      aria-label="Échelle racine carrée des contraintes"
                      checked={stressSqrt}
                      onChange={(e) => setStressSqrt(e.target.checked)}
                    />{' '}
                    Échelle √
                  </label>
                  {colorMaximum == null && (
                    <label>
                      Plafond{' '}
                      <select
                        disabled={!!failure}
                        aria-label="Plafond de l’échelle de contraintes"
                        value={stressCap}
                        onChange={(e) => setStressCap(e.target.value as '1' | '0.5' | '0.25')}
                      >
                        <option value="1">100 % (pic)</option>
                        <option value="0.5">50 % du pic</option>
                        <option value="0.25">25 % du pic</option>
                      </select>
                    </label>
                  )}
                </>
              )}
            </div>
          )}
        </div>
        {data.kind === 'result' && !textured && (
          <div className="load-overlay-control">
            {data.load_context?.status === 'available' ? (
              <>
                <label>
                  <input
                    disabled={!!failure}
                    type="checkbox"
                    checked={showLoads}
                    onChange={(e) => setShowLoads(e.target.checked)}
                  />{' '}
                  Appuis et charges
                </label>
                <span>Bleu : appuis · violet : pression · noir : poids propre</span>
              </>
            ) : (
              <span>
                Appuis et charges :{' '}
                {data.load_context?.status === 'unavailable'
                  ? data.load_context.reason
                  : 'données historiques non disponibles.'}
              </span>
            )}
          </div>
        )}
        <Suspense fallback={null}>
          <AppearancePanel
            appearance={appearance}
            grade={materialGrade}
            setAppearance={setAppearance}
            disabled={!!failure}
            metalVisible={metalVisible}
            composing={!!worn}
            situated={inSite}
            sun={sun}
            setSun={setSun}
            onCapture={data.kind === 'geometry' || textured ? capture : undefined}
          />
        </Suspense>
        {data.kind === 'result' && !textured && (
          <div className="view3d-options">
            <label>
              <input disabled={!!failure} type="checkbox" checked={wire} onChange={(e) => setWire(e.target.checked)} />{' '}
              Voir le maillage
            </label>
            <label>
              <input
                disabled={!!failure}
                type="checkbox"
                checked={reference}
                onChange={(e) => setReference(e.target.checked)}
              />{' '}
              Référence non déformée
            </label>
            <label>
              Coupe{' '}
              <select
                disabled={!!failure}
                aria-label="Axe de coupe"
                value={clipAxis}
                onChange={(e) => setClipAxis(e.target.value as Axis)}
              >
                <option value="x">X</option>
                <option value="y">Y</option>
                <option value="z">Z</option>
              </select>
            </label>
            <label>
              Plan {clipAxis.toUpperCase()}{' '}
              <input
                disabled={!!failure}
                aria-label="Position du plan de coupe"
                type="range"
                min={0}
                max={1}
                step={0.01}
                value={clip}
                onChange={(e) => setClip(Number(e.target.value))}
              />
            </label>
            <span>
              Plan {clipAxis.toUpperCase()} = {fmt(spec.position_mm)} mm. La face coupée n’est pas une contrainte
              calculée.
            </span>
            <button type="button" onClick={capture} disabled={!!failure}>
              Capture annotée
            </button>
          </div>
        )}
      </details>
      {data.kind === 'geometry' && (
        <div className="view3d-options">
          <button type="button" disabled={unsaved || !data.current} onClick={() => setBendingOpen(true)}>
            Pliage atelier
          </button>
          {(unsaved || !data.current) && <span>Enregistrez et analysez le panneau pour préparer son pli.</span>}
        </div>
      )}
      <div className="view3d-stage">
        <div ref={host} className="view3d-canvas" />
        <p id={described} className="sr-only">
          {sceneDescription({
            data,
            view: aimed,
            caption: metalVisible ? appearanceCaption(shownAppearance, inSite) : undefined,
            field: shownField,
            maximum: shownMax,
            fixed: !!situation?.photo,
          })}
        </p>
        {failure && (
          <div role="alert" className="view3d-failure" data-webgl="f09">
            <p>{failure}</p>
            {onExit && (
              <button type="button" onClick={onExit}>
                Revenir au dessin 2D
              </button>
            )}
          </div>
        )}
        {!failure && (
          <>
            <div className="view3d-caption">
              {data.kind === 'result' && amplificationCaption(scale)}
              {showLoads &&
                data.load_context?.status === 'available' &&
                data.peak_normal?.displacement_mm &&
                Math.abs(data.peak_normal.signed_mm) >= 0.0005 && (
                  <div className="view3d-peak">
                    <i aria-hidden="true" /> Flèche normale {fmt(data.peak_normal.signed_mm)} mm
                    {' · '}X {fmt(data.peak_normal.position_mm[0])}, Y {fmt(data.peak_normal.position_mm[1])} mm
                  </div>
                )}
              {reference ? ' · référence non déformée, pas un pli permanent' : ''}
              {data.kind === 'result' && <br />}
              {metalVisible
                ? appearanceCaption(shownAppearance, inSite)
                : deflection
                  ? 'Flèche |Uz| · bleu 0 → rouge ' + fmt(shownMax) + ' mm'
                  : shownField === 'stress'
                    ? 'Von Mises' +
                      (useSqrt ? ' (√)' : '') +
                      ' · bleu 0 → rouge ' +
                      fmt(shownMax) +
                      (saturated ? '+' : '') +
                      ' MPa'
                    : 'Rapport à la limite élastique'}
              {showLoads && data.load_context?.status === 'available' && (
                <div>
                  Appuis bleus · poids appliqué {fmt(Math.hypot(...data.load_context.gravity_force_N))} N (flèche noire)
                </div>
              )}
              <br />
              {inSite ? (
                <>{situationCaption(place, photo, standing)} · décor illustratif, fixations non calculées</>
              ) : (
                <>
                  {projection === 'orthographic' ? 'Projection orthographique' : 'Projection perspective'} · mm · X
                  rouge · Y vert · Z bleu
                </>
              )}
            </div>
            <div className="view3d-probe" aria-live="polite">
              {probe
                ? 'Sonde mémorisée · ' + probe
                : hover || (situation?.photo ? 'Point de vue fixé par la photo' : POINTER_HINT)}
            </div>
          </>
        )}
      </div>
      {data.kind === 'result' && !textured && (
        <Suspense fallback={null}>
          <DeflectionPanel
            key={data.run_id}
            data={data}
            scale={scale}
            setScale={setScale}
            reference={reference}
            setReference={setReference}
            onProbe={setProbe}
            disabled={!!failure}
            steered={viewId !== 'solo' || (amplification !== undefined && !onAmplification)}
          />
        </Suspense>
      )}
      {inSite && (
        <Suspense fallback={null}>
          <SituationPanel
            setting={place}
            setSetting={setPlace}
            photo={photo}
            setPhoto={setPhoto}
            notes={notes}
            measured={situated.measured}
            planted={situated.site?.supports === 'ground_stakes'}
            standing={standing}
            onStand={() => scene.current?.setSituation()}
            onCapture={capture}
            sun={sun}
            setSun={setSun}
            disabled={!!failure}
          />
        </Suspense>
      )}
      {data.kind === 'result' && !textured && (
        <>
          {(shownField === 'stress' || shownField === 'deflection') && (
            <div className="stress-legend">
              <strong>
                {deflection
                  ? 'Amplitude du déplacement normal |Uz| · mm'
                  : `Contrainte équivalente de von Mises · MPa${useSqrt ? ' (échelle √)' : ''}`}
              </strong>
              <div style={{ '--legend-gradient': legendGradient } as CSSProperties} />
              <div className="legend-values">
                <span>0</span>
                <span>{fmt(useSqrt ? shownMax / 4 : shownMax / 2)}</span>
                <span>
                  {fmt(shownMax)}
                  {saturated ? '+' : ''}
                </span>
              </div>
              {saturated && (
                <p className="helper">
                  Plage plafonnée : pic calculé {fmt(physicalMax)} MPa (valeurs physiques et sondes inchangées).
                </p>
              )}
            </div>
          )}
          {field === 'yield' && yieldAllowed && (
            <div className="stress-legend">
              <strong>Rapport élastique σVM / limite renseignée · sans unité</strong>
              <div style={{ '--legend-gradient': ratioGradient } as CSSProperties} />
              <div className="legend-values">
                <span>0</span>
                <span>1 · limite atteinte</span>
                <span>≥ 2</span>
              </div>
            </div>
          )}
        </>
      )}
      {bendingOpen && (
        <Suspense fallback={<p role="status">Chargement du pliage atelier…</p>}>
          <WorkshopBending
            project={bendingProject}
            key={JSON.stringify([data.revision_id, data.panel, data.width_mm, data.height_mm, data.thickness_mm])}
            data={data}
            materialName={materialName}
            materialGrade={materialGrade}
            onClose={() => setBendingOpen(false)}
          />
        </Suspense>
      )}
    </section>
  );
}
