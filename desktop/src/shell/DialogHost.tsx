import { lazy, Suspense, type ReactNode } from 'react';
import type { Command } from '../commands';
import type { ProjectActions } from '../hooks/useProjectActions';
import type { JourneyStep } from '../journeyContract';
import type { Data, Setter, VariantDialog } from '../workbench/types';
import type { WorkbenchModel } from './workbenchModel';
// Opened on demand only: kept out of the main bundle.
const CommandPalette = lazy(() => import('../CommandPalette'));
const DebugPanel = lazy(() => import('../DebugPanel'));
const FormatAdaptationDialog = lazy(() => import('../FormatAdaptationDialog'));
const ImportFramingDialog = lazy(() => import('../ImportFramingDialog'));
const ImportPreviewDialog = lazy(() => import('../ImportPreviewDialog'));
const PanelSeriesDialog = lazy(() => import('../PanelSeriesDialog'));
const ProjectVariantDialog = lazy(() => import('../ProjectVariantDialog'));

/** One boundary per window, so loading one never hides another that is already open. */
function Loading({ children }: { children: ReactNode }) {
  return <Suspense fallback={<p role="status">Chargement de la fenêtre…</p>}>{children}</Suspense>;
}

type DialogHostProps = {
  data: Data | null;
  config: Data | null;
  busy: boolean;
  unsaved: boolean;
  unconfirmedProject: boolean;
  error: string;
  perform: (payload: Data) => Promise<Data | undefined>;
  model: WorkbenchModel;
  actions: ProjectActions;
  panel: number;
  setPanel: Setter<number>;
  edit: (section: string, key: string, value: any) => void;
  journeyStep: JourneyStep;
  goStep: (step: JourneyStep) => void;
  palette: boolean;
  commandList: Command[];
  onCommand: (id: string) => void;
  closePalette: () => void;
  importPreviewOpen: boolean;
  setImportPreviewOpen: Setter<boolean>;
  variantDialog: VariantDialog;
  setVariantDialog: Setter<VariantDialog>;
  framingOpen: boolean;
  setFramingOpen: Setter<boolean>;
  debugOpen: boolean;
  setDebugOpen: Setter<boolean>;
};

/** Windows opened over the workspace: command palette, import comparison, project variant, framing, debug log. */
export function DialogHost({
  data,
  config,
  busy,
  unsaved,
  unconfirmedProject,
  error,
  perform,
  model,
  actions,
  panel,
  setPanel,
  edit,
  journeyStep,
  goStep,
  palette,
  commandList,
  onCommand,
  closePalette,
  importPreviewOpen,
  setImportPreviewOpen,
  variantDialog,
  setVariantDialog,
  framingOpen,
  setFramingOpen,
  debugOpen,
  setDebugOpen,
}: DialogHostProps) {
  const { framingAvailable, framingSource, photoSource, activeFraming } = model;
  return (
    <>
      {palette && (
        <Loading>
          <CommandPalette commands={commandList} onRun={onCommand} onClose={closePalette} />
        </Loading>
      )}
      {importPreviewOpen && data && config && (
        <Loading>
          <ImportPreviewDialog
            data={data}
            config={config}
            panel={panel}
            setPanel={setPanel}
            edit={edit}
            busy={busy}
            perform={perform}
            error={error}
            returnTo={journeyStep === 'cutting' ? 'cutting' : 'motif'}
            onFrame={framingAvailable ? actions.frameImport : undefined}
            frameDisabled={unsaved || unconfirmedProject}
            onApplied={() => {
              setImportPreviewOpen(false);
              goStep('cutting');
            }}
            onClose={() => setImportPreviewOpen(false)}
          />
        </Loading>
      )}
      {variantDialog === 'format' && data && (
        <Loading>
          <FormatAdaptationDialog
            path={data.path}
            name={data.project.name}
            widthMm={data.project.settings.panel_width_mm}
            heightMm={data.project.settings.panel_height_mm}
            panels={data.project.settings.panels}
            busy={busy}
            error={error}
            perform={perform}
            onCreate={(name, adaptation) => void actions.duplicateProject(name, adaptation)}
            onClose={() => setVariantDialog(false)}
          />
        </Loading>
      )}
      {variantDialog === 'series' && data && (
        <Loading>
          <PanelSeriesDialog
            path={data.path}
            name={data.project.name}
            settings={data.project.settings}
            panel={panel}
            busy={busy}
            error={error}
            perform={perform}
            onCreate={(name, series) => void actions.duplicateProject(name, { series })}
            onClose={() => setVariantDialog(false)}
          />
        </Loading>
      )}
      {variantDialog === true && data && (
        <Loading>
          <ProjectVariantDialog
            name={data.project.name}
            busy={busy}
            error={error}
            onCreate={(name) => void actions.duplicateProject(name)}
            onClose={() => setVariantDialog(false)}
          />
        </Loading>
      )}
      {framingOpen && data && framingAvailable && framingSource && (
        <Loading>
          <ImportFramingDialog
            key={`${data.path}:${data.project.source.sha256}`}
            input={framingSource}
            thickness={data.project.settings.thickness_mm}
            base={{ path: data.path, updated_utc: data.project.updated_utc, source_sha256: data.project.source.sha256 }}
            dimensions={{
              panel_width_mm: data.project.settings.panel_width_mm,
              panel_height_mm: data.project.settings.panel_height_mm,
              panels: data.project.settings.panels,
              gap_mm: data.project.settings.gap_mm,
            }}
            saved={activeFraming?.options}
            busy={busy}
            error={error}
            onClose={() => setFramingOpen(false)}
            onApply={actions.applyFraming}
            photo={photoSource}
            onStraighten={actions.straightenPhoto}
          />
        </Loading>
      )}
      {debugOpen && (
        <Loading>
          <DebugPanel onClose={() => setDebugOpen(false)} />
        </Loading>
      )}
    </>
  );
}
