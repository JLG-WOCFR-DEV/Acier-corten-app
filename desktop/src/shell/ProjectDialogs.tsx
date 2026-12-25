import { lazy, Suspense, useState } from 'react';
import type { CuttingSpec, ImageMaskImport } from '../cuttingPrompt';
import type { ViewData } from '../plateGeometry';
import SettingsRecovery from '../SettingsRecovery';
import type { Data } from '../workbench/types';
// Opened from Outils only: kept out of the main bundle.
const SiteDialog = lazy(() => import('../SiteDialog'));
const WorkshopProfile = lazy(() => import('../WorkshopProfile'));
const WorkshopBending = lazy(() => import('../WorkshopBending'));
// Loaded at its first opening, then kept mounted so its draft survives closing it.
const CuttingPromptWorkflow = lazy(() => import('../CuttingPromptWorkflow'));

type ProjectDialogsProps = {
  data: Data | null;
  config: Data | null;
  native: boolean;
  busy: boolean;
  unsaved: boolean;
  abandoned: number;
  error: string;
  perform: (payload: Data) => Promise<Data | undefined>;
  cancel?: () => Promise<unknown>;
  background: (payload: Data) => Promise<Data>;
  workshopOpen: boolean;
  workshopField: 'material' | 'workshop';
  onWorkshopClose: () => void;
  siteOpen: boolean;
  onSiteClose: () => void;
  dossierBending: { path: string; view: ViewData } | null;
  onBendingClose: () => void;
  cuttingOpen: boolean;
  onCuttingClose: () => void;
  onImportMask?: (mask: ImageMaskImport, path?: string) => Promise<boolean>;
  onCreateGenerated: (
    svg: string,
    spec: CuttingSpec,
    prompt: string,
    repairDisconnected?: boolean,
    description?: string,
    workshop?: import('../workshopForm').WorkshopProfile,
    generation?: import('../cuttingPrompt').LocalDesign,
  ) => Promise<boolean>;
  onSettingsRestore: (config: Data) => void;
};

/** Dialogs and recovery that act on the open project, rendered before the workspace: workshop profile, site and mounting, bending, idea prompt, settings copies. */
export function ProjectDialogs({
  data,
  config,
  native,
  busy,
  unsaved,
  abandoned,
  error,
  perform,
  background,
  cancel,
  workshopOpen,
  workshopField,
  onWorkshopClose,
  siteOpen,
  onSiteClose,
  dossierBending,
  onBendingClose,
  cuttingOpen,
  onCuttingClose,
  onCreateGenerated,
  onImportMask,
  onSettingsRestore,
}: ProjectDialogsProps) {
  const [cuttingLoaded, setCuttingLoaded] = useState(cuttingOpen);
  if (cuttingOpen && !cuttingLoaded) setCuttingLoaded(true);
  return (
    <>
      {data && workshopOpen && (
        <Suspense fallback={<p role="status">Chargement du profil atelier…</p>}>
          <WorkshopProfile
            key={data.path}
            path={data.path}
            perform={perform}
            error={error}
            initialField={workshopField}
            onClose={onWorkshopClose}
          />
        </Suspense>
      )}
      {data && siteOpen && (
        <Suspense fallback={<p role="status">Chargement du site et de la pose…</p>}>
          <SiteDialog
            key={data.path}
            data={data}
            native={native}
            busy={busy}
            unsaved={unsaved}
            perform={perform}
            onClose={onSiteClose}
          />
        </Suspense>
      )}
      {data && dossierBending && dossierBending.path === data.path && (
        <Suspense fallback={<p role="status">Chargement du pliage…</p>}>
          <WorkshopBending
            data={dossierBending.view}
            project={{ snapshot: data, native, busy, unsaved, perform }}
            materialName={data.project.mechanical.material.name}
            materialGrade={data.project.mechanical.material.grade}
            onClose={onBendingClose}
          />
        </Suspense>
      )}
      {cuttingLoaded && (
        <Suspense fallback={cuttingOpen ? <p role="status">Chargement de l’assistant de motif…</p> : null}>
          <CuttingPromptWorkflow
            cancel={cancel}
            key={data?.path ?? 'no-project'}
            open={cuttingOpen}
            onClose={onCuttingClose}
            native={native}
            busy={busy}
            error={error}
            settings={config?.settings}
            path={data?.path}
            perform={perform}
            onCreate={onCreateGenerated}
            onImportMask={onImportMask}
          />
        </Suspense>
      )}
      {data && config && (
        <SettingsRecovery
          key={data.path}
          data={data}
          config={config}
          unsaved={unsaved}
          abandoned={abandoned}
          native={native}
          busy={busy}
          request={background}
          onRestore={(values) => onSettingsRestore({ ...structuredClone(data.project), ...values })}
        />
      )}
    </>
  );
}
