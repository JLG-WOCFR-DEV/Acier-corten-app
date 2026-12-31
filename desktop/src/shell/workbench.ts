import type { ProtectedZone } from '../protectedZones';
import type { SetStateAction } from 'react';
import type { JourneyStep } from '../journeyContract';
import type { MachineDiagnostic } from '../machineCapabilitiesModel';
import type { ProjectActions } from '../hooks/useProjectActions';
import type { CorrectionPoints, Data, Setter } from '../workbench/types';
import type { LocateRequest, WorkbenchModel } from './workbenchModel';
import type { Pane } from '../workspacePanes';
import type { WorkspaceMemory } from '../workspaceMemory';

/** What the parameters, preview and inspection panes share about the open project. */
export type Workbench = {
  data: Data;
  config: Data;
  native: boolean;
  busy: boolean;
  /** The running task only copies the entry in progress: the fields stay open to it. */
  saving: boolean;
  unsaved: boolean;
  unconfirmedProject: boolean;
  perform: (payload: Data) => Promise<Data | undefined>;
  model: WorkbenchModel;
  actions: ProjectActions;
  capabilities: MachineDiagnostic | null;
  mode: string;
  setMode: Setter<string>;
  journeyStep: JourneyStep;
  goStep: (step: JourneyStep) => void;
  panel: number;
  setPanel: Setter<number>;
  view: string;
  setView: Setter<string>;
  setRunChoice: Setter<string>;
  solver: string;
  setSolver: Setter<string>;
  study: boolean;
  setStudy: Setter<boolean>;
  correction: string;
  setCorrection: Setter<string>;
  points: CorrectionPoints;
  setPoints: Setter<CorrectionPoints>;
  contourTolerance: number;
  setContourTolerance: Setter<number>;
  /** Protected drawing zones of the open project and panel, shared by the tools that honour them. */
  protectedZones: ProtectedZone[];
  setProtectedZones: (zones: ProtectedZone[]) => void;
  proposal: Data | null;
  setProposal: Setter<Data | null>;
  showProposal: boolean;
  setShowProposal: Setter<boolean>;
  livePreview: Data | null;
  setLivePreview: Setter<Data | null>;
  showDifferences: boolean;
  setShowDifferences: Setter<boolean>;
  correctionsOpen: boolean;
  setCorrectionsOpen: Setter<boolean>;
  setFinding: (value: SetStateAction<Data | null>) => void;
  /** Zoom, scroll and filters found again when a screen of the workshop comes back. */
  memory: WorkspaceMemory;
  openedPanes: Record<Pane, boolean>;
  /** Selects a finding from a list and shows it on the drawing; `context` from `findingContext` for another panel. */
  locateFinding: (finding: Data | null, context?: string) => void;
  locateRequest: LocateRequest | null;
  setError: Setter<string>;
  historyOpen: boolean;
  setHistoryOpen: Setter<boolean>;
  edit: (section: string, key: string, value: any) => void;
  mechanical: (key: string, value: any) => void;
  nested: (section: string, key: string, value: any) => void;
};
