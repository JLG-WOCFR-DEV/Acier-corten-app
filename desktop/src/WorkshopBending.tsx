import { observeCanvasSize } from './view3d/observeCanvasSize';
import {
  detectWebglRendererName,
  readGraphicsQuality,
  resolveGraphicsProfile,
  subscribeGraphicsQuality,
} from './view3d/graphicsQuality';
import { copyText, downloadText } from './services/browserFiles';
import { errorMessage } from './actionableError';
import { preferencesStorage } from './services/preferencesStore';
import { ActionIcon, IconButton } from './ActionIcon';
import { useEffect, useMemo, useRef, useState } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import type { ViewData } from './plateGeometry';
import { createMetalMaterials, createStudioEnvironment } from './metalRendering';
import { appearanceKey, defaultAppearance, parseAppearance, projectAppearance } from './materialAppearance';
import {
  bendProgress,
  bendSetup,
  bendStage,
  bendingScope,
  defaultBend,
  workshopBendNote,
  type BendSpec,
} from './workshopBendingModel';
import { bendEnvelope, deformBendGeometry, prepareBendGeometry, type PreparedBend } from './bendGeometry';
import BendingStudyForm from './BendingStudyForm';
import {
  bendingStudyNote,
  emptyBendingStudy,
  readStudyDraft,
  parseBendingStudy,
  serializeStudyDraft,
  studyStorageKey,
  type BendingStudy,
} from './bendingStudy';
import { listenOrbitKeys } from './view3d/orbitKeys';
import { reducedMotion } from './theme/motion';
import './workshopBending.css';
import { savedBending, type BendingProject } from './bendingDossier';
import { useBendingDossier } from './hooks/useBendingDossier';

const fmt = (v: number) => new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 2 }).format(v);
function BendingViewport({
  data,
  spec,
  progress,
  materialGrade,
}: {
  data: ViewData;
  spec: BendSpec;
  progress: number;
  materialGrade?: string | null;
}) {
  const host = useRef<HTMLDivElement>(null),
    state = useRef<any>(null),
    reframe = useRef<(scene: any) => void>(() => {});
  const latest = useRef({ data, spec, progress });
  latest.current = { data, spec, progress };
  const [error, setError] = useState('');
  useEffect(() => {
    const el = host.current!;
    let renderer: THREE.WebGLRenderer | undefined,
      controls: OrbitControls | undefined,
      disposeEnv: (() => void) | undefined,
      materials: ReturnType<typeof createMetalMaterials> | undefined,
      light: THREE.DirectionalLight | undefined,
      stopSizing: (() => void) | undefined,
      stopQuality: (() => void) | undefined,
      closing = false;
    let qualityMode = readGraphicsQuality();
    const failed = () =>
      setError('L’aperçu 3D est indisponible. Les réglages et la fiche atelier restent accessibles.');
    const lost = (event: Event) => {
      event.preventDefault();
      if (!closing) {
        if (state.current) state.current.lost = true;
        failed();
      }
    };
    try {
      const initialProfile = resolveGraphicsProfile(qualityMode);
      renderer = new THREE.WebGLRenderer({ antialias: initialProfile.antialias });
      detectWebglRendererName(renderer);
      const profile = resolveGraphicsProfile(qualityMode);
      renderer.setClearColor('#e4e4e2');
      renderer.outputColorSpace = THREE.SRGBColorSpace;
      renderer.toneMapping = THREE.NeutralToneMapping;
      renderer.domElement.addEventListener('webglcontextlost', lost);
      el.append(renderer.domElement);
      const scene = new THREE.Scene(),
        camera = new THREE.PerspectiveCamera(36, 1, 0.01, 100000);
      controls = new OrbitControls(camera, renderer.domElement);
      controls.enableDamping = false;
      listenOrbitKeys(renderer.domElement, { camera, controls }, 'Pliage géométrique en 3D', {
        reset: () => {
          if (state.current?.prepared && !state.current.lost) reframe.current(state.current);
        },
      });
      let appearance;
      try {
        appearance = parseAppearance(preferencesStorage.getItem(appearanceKey));
      } catch {
        appearance = defaultAppearance;
      }
      materials = createMetalMaterials(
        projectAppearance(appearance, materialGrade),
        new THREE.Plane(new THREE.Vector3(0, 0, -1), 1e6),
        Math.min(profile.maxAnisotropy, renderer.capabilities.getMaxAnisotropy()),
        undefined,
        () => state.current?.render(),
        profile.noTile,
      );
      disposeEnv = createStudioEnvironment(renderer, scene, () => state.current?.render());
      scene.add(new THREE.HemisphereLight('#ffffff', '#77736c', 0.6));
      light = new THREE.DirectionalLight('#ffffff', 2.2);
      scene.add(light);
      const mesh = new THREE.Mesh(new THREE.BufferGeometry(), [materials.face, materials.edge]);
      scene.add(mesh);
      const s = {
        renderer,
        scene,
        camera,
        controls,
        mesh,
        materials,
        prepared: null as PreparedBend | null,
        envelope: null as THREE.Box3 | null,
        lost: false,
        light,
        render: () => {
          if (!s.lost) s.renderer.render(scene, camera);
        },
      };
      state.current = s;
      const span = Math.max(data.width_mm, data.height_mm, 1);
      light.position.set(span, span, span * 2);
      controls.minDistance = span * 0.03;
      controls.maxDistance = span * 15;
      stopSizing = observeCanvasSize(
        el,
        (w, h, ratio) => {
          if (s.lost) return;
          if (renderer!.getPixelRatio() !== ratio) renderer!.setPixelRatio(ratio);
          renderer!.setSize(w, h, false);
          camera.aspect = w / h;
          camera.updateProjectionMatrix();
          if (s.prepared) frame(s);
          s.render();
        },
        () => resolveGraphicsProfile(qualityMode).maxPixelRatio,
      );
      stopQuality = subscribeGraphicsQuality((nextMode) => {
        qualityMode = nextMode;
        if (s.lost) return;
        const nextProfile = resolveGraphicsProfile(nextMode);
        materials?.setNoTile(nextProfile.noTile);
        const ratio = Math.min(globalThis.devicePixelRatio || 1, nextProfile.maxPixelRatio);
        if (renderer!.getPixelRatio() !== ratio) renderer!.setPixelRatio(ratio);
        if (el.clientWidth && el.clientHeight) renderer!.setSize(el.clientWidth, el.clientHeight, false);
        s.render();
      });
      controls.addEventListener('change', s.render);
    } catch {
      failed();
    }
    return () => {
      closing = true;
      const s = state.current;
      if (s) s.lost = true;
      stopQuality?.();
      stopSizing?.();
      controls?.dispose();
      s?.mesh.geometry.dispose();
      light?.dispose();
      materials?.dispose();
      disposeEnv?.();
      renderer?.domElement.removeEventListener('webglcontextlost', lost);
      renderer?.dispose();
      renderer?.forceContextLoss();
      renderer?.domElement.remove();
      state.current = null;
    };
  }, [materialGrade]);
  useEffect(() => {
    const s = state.current;
    if (!s || s.lost) return;
    try {
      const next = prepareBendGeometry(data, spec, s.materials.tileMm);
      s.mesh.geometry.dispose();
      s.mesh.geometry = next.geometry;
      s.prepared = next;
      s.envelope = bendEnvelope(data, spec);
      deformBendGeometry(next, latest.current.progress);
      frame(s);
      setError('');
      s.render();
    } catch (e) {
      s.mesh.visible = false;
      setError(e instanceof Error ? e.message : 'Aperçu géométrique indisponible.');
    }
  }, [data, spec.axis, spec.positionMm, spec.angleDeg, spec.radiusMm]);
  useEffect(() => {
    const s = state.current;
    if (!s?.prepared || s.lost) return;
    deformBendGeometry(s.prepared, progress);
    s.render();
  }, [progress]);
  function frame(s: any) {
    s.mesh.visible = true;
    const box = (s.envelope ?? s.mesh.geometry.boundingBox) as THREE.Box3,
      center = box.getCenter(new THREE.Vector3());
    // A fixed envelope avoids zooming in and out while the prescribed path runs.
    const span = Math.max(data.width_mm, data.height_mm, 1),
      radius = box.getBoundingSphere(new THREE.Sphere()).radius;
    const halfFov = Math.min(Math.PI / 10, Math.atan(Math.tan(Math.PI / 10) * s.camera.aspect)),
      distance = (radius * 1.1) / Math.sin(halfFov);
    const sign = Math.sign(spec.angleDeg) || 1,
      direction = spec.axis === 'vertical' ? new THREE.Vector3(-0.8, 0.35, sign) : new THREE.Vector3(0.35, -0.8, sign);
    s.camera.near = span / 10000;
    s.camera.far = span * 100;
    s.camera.updateProjectionMatrix();
    s.camera.position.copy(center).add(direction.normalize().multiplyScalar(distance));
    s.controls.target.copy(center);
    s.controls.update();
  }
  reframe.current = frame;
  return (
    <div className="bend-viewport" ref={host}>
      {error ? (
        <p role="alert" className="bend-view-error">
          {error}
        </p>
      ) : (
        <IconButton
          className="absolute top-2.5 right-2.5 z-1"
          label="Recentrer"
          icon="frame"
          onClick={() => {
            if (state.current?.prepared && !state.current.lost) frame(state.current);
          }}
        />
      )}
    </div>
  );
}

export default function WorkshopBending({
  data,
  materialName,
  materialGrade,
  onClose,
  project,
}: {
  data: ViewData;
  materialName: string;
  materialGrade?: string | null;
  onClose: () => void;
  project?: BendingProject;
}) {
  const stored = savedBending(data, project);
  const dossier = useBendingDossier(data, project);
  const dialog = useRef<HTMLDialogElement>(null),
    [spec, setSpec] = useState(() => (stored ? { ...stored.spec } : defaultBend(data)));
  const [stage, setStage] = useState(1),
    [playing, setPlaying] = useState(false),
    [repeat, setRepeat] = useState(stored?.repeat ?? false),
    [message, setMessage] = useState('');
  const storageKey = studyStorageKey(data);
  const legacyRaw = useRef(dossier.local.raw);
  const [studyDraft, setStudyDraft] = useState<{ study: BendingStudy; message: string }>(() => {
    if (project)
      return {
        study: stored ? parseBendingStudy(stored.study) : emptyBendingStudy(),
        message: stored
          ? 'Pliage enregistré dans le projet.'
          : 'Enregistrez le pliage pour le conserver dans le projet.',
      };
    try {
      const saved = storageKey ? preferencesStorage.getItem(storageKey) : null;
      return {
        study: readStudyDraft(saved),
        message: saved
          ? 'Dossier restauré pour cette révision ; portée des limites à reconfirmer.'
          : storageKey
            ? 'Les saisies seront conservées localement pour cette révision du panneau.'
            : 'Dossier disponible dans cette fenêtre ; aucune révision enregistrée.',
      };
    } catch {
      return {
        study: emptyBendingStudy(),
        message: 'Le dossier local est illisible ou indisponible. Il reste conservé.',
      };
    }
  });
  function editStudy(study: BendingStudy) {
    dossier.edited();
    const contextKeys = [
      'materialCurve',
      'grade',
      'deliveryState',
      'certificate',
      'curveSource',
      'cyclicSource',
      'damageSource',
      'rolling',
      'edges',
      'method',
      'dieOpeningMm',
      'punchRadiusMm',
      'toolSource',
      'minRadiusMm',
      'minFlangeMm',
      'limitSource',
    ] as const;
    if (contextKeys.some((key) => study[key] !== studyDraft.study[key])) study = { ...study, limitsApplicable: false };
    let message = 'Dossier disponible dans cette fenêtre ; aucune révision enregistrée.';
    if (project) {
      message = 'Saisie à enregistrer dans le projet.';
    } else if (storageKey && !dossier.local.issue) {
      try {
        if (preferencesStorage.getItem(storageKey) !== legacyRaw.current) throw Error('Local copy changed');
        const next = serializeStudyDraft(study);
        preferencesStorage.setItem(storageKey, next);
        legacyRaw.current = next;
        message = 'Dossier enregistré localement pour cette révision du panneau.';
      } catch {
        message = 'Cette saisie n’a pas été enregistrée : vérifiez les valeurs ou la disponibilité du stockage local.';
      }
    }
    setStudyDraft({ study, message });
    setMessage('');
  }
  const setup = useMemo(() => bendSetup(data, spec), [data, spec]);
  const duration = repeat ? 3 : 1,
    progress = bendProgress(Math.min(stage, 3));
  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null;
    dialog.current?.showModal();
    return () => {
      dialog.current?.close();
      previous?.focus();
    };
  }, []);
  useEffect(() => {
    if (!playing || !setup.valid) return;
    let frame = 0,
      last = 0;
    const tick = (time: number) => {
      if (last) {
        const delta = Math.min(0.1, (time - last) / 1000);
        setStage((s) => {
          const next = Math.min(duration, s + delta / 2);
          return next;
        });
      }
      last = time;
      frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [playing, setup.valid, duration]);
  useEffect(() => {
    if (stage >= duration) setPlaying(false);
  }, [stage, duration]);
  function edit(key: keyof BendSpec, value: BendSpec[keyof BendSpec]) {
    dossier.edited();
    setStudyDraft((d) => ({
      ...d,
      message: project ? 'Pliage à enregistrer.' : d.message,
      study: { ...d.study, limitsApplicable: false },
    }));
    setPlaying(false);
    setMessage('');
    setSpec((s) => ({ ...s, [key]: value }));
  }
  function number(
    key: 'positionMm' | 'angleDeg' | 'radiusMm',
    label: string,
    unit: string,
    min?: number,
    max?: number,
  ) {
    return (
      <label>
        {label}
        <div className="bend-number">
          <input
            aria-label={label}
            type="number"
            value={Number.isFinite(spec[key]) ? spec[key] : ''}
            step="any"
            min={min}
            max={max}
            onChange={(e) => edit(key, e.target.value === '' ? Number.NaN : e.target.valueAsNumber)}
          />
          <span>{unit}</span>
        </div>
      </label>
    );
  }
  function note() {
    return (
      workshopBendNote(data, spec, materialName, repeat) +
      '\n\n' +
      bendingStudyNote(data, spec, repeat, studyDraft.study)
    );
  }
  async function copy() {
    try {
      await copyText(note());
      setMessage('Fiche copiée. Vous pouvez la transmettre à l’atelier.');
    } catch {
      setMessage('Copie indisponible ; utilisez Télécharger la fiche.');
    }
  }
  async function download() {
    try {
      await downloadText(note(), `pliage-atelier-panneau-${data.panel}.txt`, 'text/plain;charset=utf-8');
      setMessage('Téléchargement proposé.');
    } catch (error) {
      setMessage(errorMessage(error));
    }
  }
  return (
    <dialog
      ref={dialog}
      className="workshop-bending"
      aria-labelledby="bend-title"
      onCancel={(e) => {
        e.preventDefault();
        if (!dossier.pending) onClose();
      }}
    >
      <header>
        <div>
          <h2 id="bend-title">Pliage atelier</h2>
          <p>Un pli droit · aperçu géométrique sur le panneau analysé</p>
        </div>
        <IconButton autoFocus label="Fermer" icon="close" disabled={dossier.pending} onClick={onClose} />
      </header>
      <details className="bend-scope">
        <summary>Portée de l’aperçu</summary>
        <p>{bendingScope}</p>
      </details>
      <fieldset disabled={dossier.pending || !!project?.busy} className="bend-editable">
        <div className="bend-workspace">
          <section className="bend-form" aria-label="Réglages du pli">
            <p>
              Panneau {data.panel} · {fmt(data.width_mm)} × {fmt(data.height_mm)} mm · {fmt(data.thickness_mm)} mm
              d’épaisseur.
            </p>
            <p>
              Matière : <strong>{materialName || 'non renseignée'}</strong>.
            </p>
            <label>
              Direction du pli
              <select
                aria-label="Direction du pli"
                value={spec.axis}
                onChange={(e) => {
                  dossier.edited();
                  const axis = e.target.value as BendSpec['axis'];
                  setStudyDraft((d) => ({
                    ...d,
                    message: project ? 'Pliage à enregistrer.' : d.message,
                    study: { ...d.study, limitsApplicable: false },
                  }));
                  setPlaying(false);
                  setSpec((s) => ({
                    ...s,
                    axis,
                    positionMm: (axis === 'vertical' ? data.width_mm : data.height_mm) / 2,
                  }));
                }}
              >
                <option value="vertical">Vertical · parallèle à Y</option>
                <option value="horizontal">Horizontal · parallèle à X</option>
              </select>
            </label>
            {number(
              'positionMm',
              spec.axis === 'vertical'
                ? 'Centre du pli depuis le bord gauche'
                : 'Centre du pli depuis le bord inférieur',
              'mm',
              0,
              setup.extent,
            )}
            {number('angleDeg', 'Rotation depuis le panneau à plat', '°', -150, 150)}
            {number('radiusMm', 'Rayon intérieur cible', 'mm', 0.001)}
            <p>
              Le côté {spec.axis === 'vertical' ? 'droit' : 'supérieur'} se rabat. Le rayon initial est un réglage
              d’aperçu, pas un minimum admissible. L’angle négatif plie vers −Z.
            </p>
            <label className="bend-check">
              <input
                type="checkbox"
                checked={repeat}
                onChange={(e) => {
                  dossier.edited();
                  setStudyDraft((d) => ({
                    ...d,
                    message: project ? 'Pliage à enregistrer.' : d.message,
                    study: { ...d.study, limitsApplicable: false },
                  }));
                  setPlaying(false);
                  setRepeat(e.target.checked);
                  setStage((s) => Math.min(s, e.target.checked ? 3 : 1));
                }}
              />
              Explorer pliage → dépliage → repliage
            </label>
            <p>
              Le retour à plat est imposé pour explorer les formes. Il ne démontre pas qu’un redressement est possible
              sans fissure.
            </p>
            {setup.errors.length > 0 && (
              <ul className="bend-errors" role="alert">
                {setup.errors.map((e) => (
                  <li key={e}>{e}</li>
                ))}
              </ul>
            )}
            {setup.warnings.length > 0 && (
              <ul className="bend-warnings">
                {setup.warnings.map((e) => (
                  <li key={e}>{e}</li>
                ))}
              </ul>
            )}
          </section>
          <section className="bend-preview" aria-label="Séquence de pliage">
            {setup.valid ? (
              <BendingViewport data={data} spec={spec} progress={progress} materialGrade={materialGrade} />
            ) : (
              <div className="bend-placeholder">Corrigez les réglages pour afficher le pli.</div>
            )}
            <label className="bend-stage">
              Étape géométrique :{' '}
              <strong>
                {bendStage(stage)} · rotation {Number.isFinite(spec.angleDeg) ? fmt(spec.angleDeg * progress) : '—'}°
              </strong>
              <input
                aria-label="Étape géométrique du pliage"
                type="range"
                min={0}
                max={duration}
                step={0.01}
                value={Math.min(stage, duration)}
                disabled={!setup.valid}
                onChange={(e) => {
                  setPlaying(false);
                  setStage(Number(e.target.value));
                }}
              />
            </label>
            <div className="bend-actions">
              <button
                type="button"
                disabled={!setup.valid}
                onClick={() => {
                  // Less motion asked for: the sequence goes to its end, and the slider shows each step.
                  if (reducedMotion())
                    return setStage(stage >= duration ? 0 : Math.min(duration, Math.floor(stage) + 1));
                  if (!playing && stage >= duration) setStage(0);
                  setPlaying((p) => !p);
                }}
              >
                <ActionIcon name={playing ? 'pause' : 'play'} />
                {playing ? 'Pause' : 'Lire la séquence'}
              </button>
              <button
                type="button"
                onClick={() => {
                  setPlaying(false);
                  setStage(0);
                }}
              >
                À plat
              </button>
              <button
                type="button"
                disabled={!setup.valid}
                onClick={() => {
                  setPlaying(false);
                  setStage(1);
                }}
              >
                Plié
              </button>
              {repeat && (
                <>
                  <button
                    type="button"
                    disabled={!setup.valid}
                    onClick={() => {
                      setPlaying(false);
                      setStage(2);
                    }}
                  >
                    Déplié prescrit
                  </button>
                  <button
                    type="button"
                    disabled={!setup.valid}
                    onClick={() => {
                      setPlaying(false);
                      setStage(3);
                    }}
                  >
                    Replié prescrit
                  </button>
                </>
              )}
            </div>
            <p>
              Les ajours suivent le pli. Le panneau à plat, sa masse et ses fichiers SVG/DXF restent inchangés. Aucun
              développé de fabrication n’est produit.
            </p>
          </section>
        </div>
        <BendingStudyForm
          data={data}
          spec={spec}
          repeat={repeat}
          study={studyDraft.study}
          onChange={editStudy}
          storageMessage={studyDraft.message}
        />
      </fieldset>
      {project && (
        <section aria-label="Enregistrement du pliage" className="bend-save">
          <button
            type="button"
            disabled={dossier.locked || !setup.valid}
            onClick={async () => {
              if (await dossier.save(spec, repeat, studyDraft.study))
                setStudyDraft((d) => ({ ...d, message: 'Pliage enregistré dans le projet.' }));
            }}
          >
            <ActionIcon name="save" />
            Enregistrer le pliage
          </button>
          {dossier.saved && !dossier.conflicted && <p role="status">Pliage enregistré.</p>}
          {dossier.conflicted && (
            <p role="alert">Le projet a changé. Votre saisie reste affichée ; rouvrez le pliage avant d’enregistrer.</p>
          )}
          {project.unsaved && <p role="status">Enregistrez les réglages du panneau avant le pliage.</p>}
          {dossier.local.study && (
            <details>
              <summary>Ancienne copie locale</summary>
              <p>
                Reprendre ses références pour ce pli. Les limites seront à confirmer ; la copie originale sera
                conservée.
              </p>
              <button
                type="button"
                disabled={dossier.locked || !setup.valid}
                onClick={async () => {
                  if (await dossier.save(spec, repeat, studyDraft.study, true))
                    setStudyDraft({
                      study: dossier.local.study!,
                      message: 'Copie locale reprise et conservée dans le projet.',
                    });
                }}
              >
                <ActionIcon name="copy" />
                Reprendre et enregistrer
              </button>
            </details>
          )}
          {dossier.local.issue && <p role="status">{dossier.local.issue}</p>}
          {dossier.issue && <p role="alert">{dossier.issue}</p>}
        </section>
      )}
      <details className="bend-validation">
        <summary>Ce qu’il faut vérifier pour plier sans casser</summary>
        <p>
          La nuance et son état de livraison, l’épaisseur, le sens de laminage, les bords découpés, le rayon admissible,
          les outils et la proximité des ajours doivent être confirmés avec Oxymax.
        </p>
        <p>
          Un repliage exige une évaluation spécifique : la limite élastique et l’allongement de la fiche matière ne
          suffisent pas à garantir l’absence de fissure. Plusieurs plis, contact avec poinçon/matrice, effort de presse
          et fatigue ne sont pas simulés dans cet aperçu.
        </p>
      </details>
      <footer>
        <button type="button" disabled={!setup.valid} onClick={() => void copy()}>
          <ActionIcon name="copy" />
          Copier la fiche
        </button>
        <button type="button" disabled={!setup.valid} onClick={download}>
          <ActionIcon name="download" />
          Télécharger la fiche
        </button>
        <span role="status">{message}</span>
      </footer>
    </dialog>
  );
}
