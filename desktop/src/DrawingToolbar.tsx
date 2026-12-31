import { useState, type KeyboardEvent } from 'react';
import { ActionIcon, IconButton, type ActionIconName } from './ActionIcon';
import type { DrawingTool, DrawingViewport } from './drawingTools';
import type { CuttingReadiness } from './cuttingReadiness';
import {
  DropdownMenu,
  DropdownMenuCheckboxItem,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuGroup,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from './components/ui/dropdown-menu';
export type DrawingActions = {
  bridgeActive: boolean;
  bridgeReason: string;
  undoReason: string;
  redoReason: string;
  onBridge: () => void;
  onUndo: () => void;
  onRedo: () => void;
  exportState: CuttingReadiness;
  exportPanel: (format: 'svg' | 'dxf' | 'step') => Promise<void>;
  onDossier: () => void;
  onInspect?: () => void;
  inspectReason?: string;
};
export type LayerChoice = {
  id: string;
  label: string;
  checked: boolean;
  /** Why there is nothing to show. */
  reason?: string;
  toggle: (checked: boolean) => void;
};
export default function DrawingToolbar({
  tool,
  viewport,
  onTool,
  onZoom,
  onFrame,
  actions,
  layers,
}: {
  tool: DrawingTool;
  viewport: DrawingViewport;
  onTool: (tool: DrawingTool) => void;
  onZoom: (factor: number) => void;
  onFrame: () => void;
  actions: DrawingActions;
  layers?: LayerChoice[];
}) {
  const [focus, setFocus] = useState('select');
  const entries: {
    id: string;
    icon: ActionIconName;
    label: string;
    pressed?: boolean;
    reason?: string;
    run: () => void;
  }[] = [
    { id: 'select', icon: 'select', label: 'Sélectionner', pressed: tool === 'select', run: () => onTool('select') },
    { id: 'pan', icon: 'pan', label: 'Déplacer le dessin', pressed: tool === 'pan', run: () => onTool('pan') },
    {
      id: 'zoomIn',
      icon: 'zoomIn',
      label: 'Agrandir',
      reason: viewport.zoom >= 6 ? 'Agrandissement maximal atteint.' : '',
      run: () => onZoom(1.25),
    },
    {
      id: 'zoomOut',
      icon: 'zoomOut',
      label: 'Réduire',
      reason: viewport.zoom <= 0.5 ? 'Réduction minimale atteinte.' : '',
      run: () => onZoom(0.8),
    },
    { id: 'frame', icon: 'frame', label: 'Recentrer', run: onFrame },
    { id: 'measure', icon: 'measure', label: 'Mesurer', pressed: tool === 'measure', run: () => onTool('measure') },
    {
      id: 'bridge',
      icon: 'bridge',
      label: 'Ajouter un pont',
      pressed: tool === 'correction' && actions.bridgeActive,
      reason: actions.bridgeReason,
      run: () => {
        onTool('correction');
        actions.onBridge();
      },
    },
    ...(actions.onInspect
      ? [
          {
            id: 'inspect',
            icon: 'search' as const,
            label: 'Inspecter le motif',
            reason: actions.inspectReason,
            run: actions.onInspect,
          },
        ]
      : []),
    { id: 'undo', icon: 'undo', label: 'Annuler la correction', reason: actions.undoReason, run: actions.onUndo },
    { id: 'redo', icon: 'redo', label: 'Rétablir la correction', reason: actions.redoReason, run: actions.onRedo },
  ];
  function navigate(event: KeyboardEvent<HTMLDivElement>) {
    if ((event.target as HTMLElement).closest('[role="menu"]')) return;
    const buttons = [...event.currentTarget.querySelectorAll<HTMLButtonElement>('button[data-drawing-tool]')];
    const index = buttons.indexOf(document.activeElement as HTMLButtonElement);
    if (index < 0) return;
    const next =
      event.key === 'ArrowRight'
        ? (index + 1) % buttons.length
        : event.key === 'ArrowLeft'
          ? (index + buttons.length - 1) % buttons.length
          : event.key === 'Home'
            ? 0
            : event.key === 'End'
              ? buttons.length - 1
              : -1;
    if (next < 0) return;
    event.preventDefault();
    buttons[next].focus();
  }
  return (
    <div
      className="drawing-tools"
      role="toolbar"
      aria-label="Outils du dessin"
      onKeyDown={navigate}
      onFocusCapture={(event) => {
        const id = (event.target as HTMLElement).closest<HTMLElement>('[data-drawing-tool]')?.dataset.drawingTool;
        if (id) setFocus(id);
      }}
    >
      {entries.map((entry) => (
        <IconButton
          key={entry.id}
          data-drawing-tool={entry.id}
          tabIndex={focus === entry.id ? 0 : -1}
          icon={entry.icon}
          label={entry.label}
          aria-pressed={entry.pressed}
          disabled={!!entry.reason}
          disabledReason={entry.reason}
          onClick={entry.run}
        />
      ))}
      <span className="drawing-zoom" aria-label="Agrandissement du dessin">
        {Math.round(viewport.zoom * 100)} %
      </span>
      <div className="drawing-menus">
        {layers && (
          <DropdownMenu>
            <DropdownMenuTrigger data-drawing-tool="layers" tabIndex={focus === 'layers' ? 0 : -1} title="Calques">
              <ActionIcon name="layers" />
              <span>Calques</span>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end" className="w-max max-w-md">
              <DropdownMenuGroup>
                <DropdownMenuLabel>À l’écran seulement</DropdownMenuLabel>
                {layers.map((layer) => (
                  <DropdownMenuCheckboxItem
                    key={layer.id}
                    data-layer-choice={layer.id}
                    checked={layer.checked && !layer.reason}
                    disabled={!!layer.reason}
                    onCheckedChange={layer.toggle}
                  >
                    {layer.reason ? `${layer.label} · ${layer.reason}` : layer.label}
                  </DropdownMenuCheckboxItem>
                ))}
              </DropdownMenuGroup>
            </DropdownMenuContent>
          </DropdownMenu>
        )}
        <DropdownMenu>
          <DropdownMenuTrigger data-drawing-tool="export" tabIndex={focus === 'export' ? 0 : -1} title="Exporter">
            <ActionIcon name="download" />
            <span>Exporter</span>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end" className="w-max max-w-md">
            <DropdownMenuGroup>
              <DropdownMenuLabel>Panneau affiché</DropdownMenuLabel>
              {!actions.exportState.canExport && <p className="drawing-export-reason">{actions.exportState.next}</p>}
              <DropdownMenuItem
                disabled={!actions.exportState.canExport}
                onClick={() => void actions.exportPanel('dxf')}
              >
                DXF · découpe
              </DropdownMenuItem>
              <DropdownMenuItem
                disabled={!actions.exportState.canExport}
                onClick={() => void actions.exportPanel('svg')}
              >
                SVG · découpe
              </DropdownMenuItem>
              <DropdownMenuItem
                disabled={!actions.exportState.canExport}
                onClick={() => void actions.exportPanel('step')}
              >
                STEP · solide 3D pour assemblage
              </DropdownMenuItem>
            </DropdownMenuGroup>
            <DropdownMenuSeparator />
            <DropdownMenuItem onClick={actions.onDossier}>Préparer un dossier ZIP…</DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
    </div>
  );
}
