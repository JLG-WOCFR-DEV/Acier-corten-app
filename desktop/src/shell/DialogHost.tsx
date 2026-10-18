import type { Command } from '../commands';
import CommandPalette from '../CommandPalette';
import DebugPanel from '../DebugPanel';
import type { ProjectActions } from '../hooks/useProjectActions';
import ImportFramingDialog from '../ImportFramingDialog';
import ImportPreviewDialog from '../ImportPreviewDialog';
import type { JourneyStep } from '../journeyContract';
import ProjectVariantDialog from '../ProjectVariantDialog';
import type { Data, Setter } from '../workbench/types';
import type { WorkbenchModel } from './workbenchModel';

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
  variantDialog: boolean;
  setVariantDialog: Setter<boolean>;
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
  const { framingAvailable, framingSource, activeFraming } = model;
  return (
    <>
      {palette && <CommandPalette commands={commandList} onRun={onCommand} onClose={closePalette} />}
      {importPreviewOpen && data && config && (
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
      )}
      {variantDialog && data && (
        <ProjectVariantDialog
          name={data.project.name}
          busy={busy}
          error={error}
          onCreate={(name) => void actions.duplicateProject(name)}
          onClose={() => setVariantDialog(false)}
        />
      )}
      {framingOpen && data && framingAvailable && framingSource && (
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
        />
      )}
      {debugOpen && <DebugPanel onClose={() => setDebugOpen(false)} />}
    </>
  );
}
