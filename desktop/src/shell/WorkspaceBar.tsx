import type { Pane } from '../workspacePanes';

const VIEWS = [
  ['2d', 'Dessin 2D'],
  ['3d', '3D · masse & contraintes'],
  ['sheet', 'Planche cotée'],
] as const;

type WorkspaceBarProps = {
  title: string;
  status: { text: string; warning: boolean };
  panels: number;
  panel: number;
  setPanel: (panel: number) => void;
  view: string;
  setView: (view: string) => void;
  /** Absent where the drawing stands alone. */
  panes?: {
    open: Record<Pane, boolean>;
    inspectionLabel: string;
    findings: number;
    onToggle: (pane: Pane) => void;
  };
};

/** One line above the settings, the drawing and the findings: panes, panel, view and state of the project. */
export function WorkspaceBar({ title, status, panels, panel, setPanel, view, setView, panes }: WorkspaceBarProps) {
  return (
    <div className="workspace-bar">
      <h2 className="sr-only">{title}</h2>
      {panes && (
        <button
          type="button"
          className="pane-toggle"
          data-pane="parameters"
          aria-controls="workbench-parameters"
          aria-expanded={panes.open.parameters}
          onClick={() => panes.onToggle('parameters')}
        >
          Réglages
        </button>
      )}
      <div className="panel-tabs" role="group" aria-label="Panneau affiché">
        {Array.from({ length: panels }, (_, i) => (
          <button
            className={panel === i + 1 ? 'selected' : ''}
            aria-pressed={panel === i + 1}
            key={i}
            onClick={() => setPanel(i + 1)}
          >
            Panneau {String(i + 1).padStart(2, '0')}
          </button>
        ))}
      </div>
      <span className={'badge ' + (status.warning ? 'warning' : 'neutral')}>{status.text}</span>
      <div className="view-switch" role="group" aria-label="Type de vue">
        {VIEWS.map(([id, label]) => (
          <button
            key={id}
            aria-pressed={view === id}
            className={view === id ? 'selected' : ''}
            onClick={() => setView(id)}
          >
            {label}
          </button>
        ))}
      </div>
      {panes && (
        <button
          type="button"
          className="pane-toggle"
          data-pane="inspection"
          aria-controls="workbench-inspection"
          aria-expanded={panes.open.inspection}
          onClick={() => panes.onToggle('inspection')}
        >
          {panes.inspectionLabel}
          {panes.findings > 0 && <small> {panes.findings}</small>}
        </button>
      )}
    </div>
  );
}
