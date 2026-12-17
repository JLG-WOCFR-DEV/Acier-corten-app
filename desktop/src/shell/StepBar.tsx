import type { ReactNode } from 'react';
import { ActionIcon } from '../ActionIcon';
import { JOURNEY_STEPS, type JourneyStep } from '../journeyContract';
import type { ToolEntry } from '../shellFrame';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle, SheetTrigger } from '@/components/ui/sheet';

type StepBarProps = {
  hasProject: boolean;
  motifsOpen: boolean;
  native: boolean;
  busy: boolean;
  mode: string;
  journeyStep: JourneyStep;
  onStep: (step: JourneyStep) => void;
  onGuide: () => void;
  onCommand: (id: string) => void;
  onProjects: () => void;
  onCompare?: () => void;
  onLibrary: () => Promise<void>;
  /** Short windows move the parameters into a sheet opened from the bar. */
  settingsSheet: boolean;
  settingsOpen: boolean;
  onSettingsOpenChange: (open: boolean) => void;
  parameters: ReactNode;
  tools: ToolEntry[];
  projectsFolder: string;
  onChooseProjectsFolder: () => Promise<void>;
  onResetProjectsFolder: () => void;
};

/** Workshop navigation: places, project steps, optional studies and the Outils menu. */
export function StepBar({
  hasProject,
  motifsOpen,
  native,
  busy,
  mode,
  journeyStep,
  onStep,
  onGuide,
  onCommand,
  onProjects,
  onCompare,
  onLibrary,
  settingsSheet,
  settingsOpen,
  onSettingsOpenChange,
  parameters,
  tools,
  projectsFolder,
  onChooseProjectsFolder,
  onResetProjectsFolder,
}: StepBarProps) {
  const diagnosticTools = tools.filter((entry) => entry.group === 'diagnostic');
  const atelierTools = tools.filter((entry) => entry.group === 'atelier');
  return (
    <nav className="tabs shell-nav" aria-label="Navigation de l’atelier">
      <div className="shell-place" role="group" aria-label="Lieux">
        <button aria-pressed={hasProject && !motifsOpen} onClick={onProjects}>
          <ActionIcon name="open" />
          Projets
        </button>
        <button aria-pressed={motifsOpen} disabled={busy} onClick={() => void onLibrary()}>
          <ActionIcon name="library" />
          Bibliothèque
        </button>
        {native && onCompare && (
          <button disabled={busy} onClick={onCompare}>
            Comparer deux projets
          </button>
        )}
      </div>
      {!motifsOpen && hasProject && (
        <>
          <div className="shell-context" role="group" aria-label="Étapes du projet">
            {JOURNEY_STEPS.map((step) => (
              <button
                key={step.id}
                aria-pressed={mode === 'geometry' && journeyStep === step.id}
                aria-current={mode === 'geometry' && journeyStep === step.id ? 'step' : undefined}
                onClick={() => onStep(step.id)}
              >
                <ActionIcon name={step.icon} />
                {step.label}
              </button>
            ))}
          </div>
          <DropdownMenu>
            <DropdownMenuTrigger aria-pressed={mode !== 'geometry'}>
              <ActionIcon name="tools" />
              Avancé
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end" className="w-auto min-w-72 max-w-sm">
              <DropdownMenuGroup>
                <DropdownMenuLabel>Études facultatives</DropdownMenuLabel>
                {[
                  ['go-mechanics', 'Mécanique'],
                  ['go-results', 'Résultats'],
                  ['go-variants', 'Épaisseurs'],
                ].map(([id, label]) => (
                  <DropdownMenuItem key={id} onClick={() => onCommand(id)}>
                    {label}
                  </DropdownMenuItem>
                ))}
                <DropdownMenuItem disabled={!native || busy} onClick={() => onCommand('workshop-profile')}>
                  Profil atelier et pliage
                </DropdownMenuItem>
              </DropdownMenuGroup>
            </DropdownMenuContent>
          </DropdownMenu>
        </>
      )}
      {settingsSheet && (
        <Sheet open={settingsOpen} onOpenChange={onSettingsOpenChange}>
          <SheetTrigger>Paramètres</SheetTrigger>
          {/* Kept mounted: a closed sheet keeps the panels' unsaved input, as its description says. */}
          <SheetContent side="left" keepMounted className="sm:max-w-md">
            <SheetHeader>
              <SheetTitle>Paramètres</SheetTitle>
              <SheetDescription>Réglages du contexte affiché. Fermer ce volet conserve la saisie.</SheetDescription>
            </SheetHeader>
            <div className="flex min-h-0 flex-1 flex-col gap-2 overflow-y-auto px-4 pb-6">{parameters}</div>
          </SheetContent>
        </Sheet>
      )}
      <DropdownMenu>
        <DropdownMenuTrigger>
          <ActionIcon name="tools" />
          Outils
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end" className="w-auto min-w-72 max-w-sm">
          <DropdownMenuGroup>
            <DropdownMenuLabel>Diagnostic</DropdownMenuLabel>
            {diagnosticTools.map((entry) => (
              <DropdownMenuItem key={entry.id} disabled={!entry.enabled} onClick={() => onCommand(entry.id)}>
                <span>{entry.label}</span>
              </DropdownMenuItem>
            ))}
          </DropdownMenuGroup>
          <DropdownMenuSeparator />
          <DropdownMenuGroup>
            <DropdownMenuLabel>Nouveaux projets</DropdownMenuLabel>
            <DropdownMenuItem disabled={!native || busy} onClick={() => void onChooseProjectsFolder()}>
              <div className="flex min-w-0 flex-col">
                <span>Choisir le dossier des projets…</span>
                <span className="text-xs text-muted-foreground">
                  {projectsFolder || 'Documents/Acier Corten (par défaut)'}
                </span>
              </div>
            </DropdownMenuItem>
            {projectsFolder && (
              <DropdownMenuItem disabled={busy} onClick={onResetProjectsFolder}>
                <span>Revenir au dossier par défaut</span>
              </DropdownMenuItem>
            )}
          </DropdownMenuGroup>
          <DropdownMenuSeparator />
          <DropdownMenuGroup>
            <DropdownMenuLabel>Atelier</DropdownMenuLabel>
            {atelierTools.map((entry) => (
              <DropdownMenuItem key={entry.id} disabled={!entry.enabled} onClick={() => onCommand(entry.id)}>
                <div className="flex min-w-0 flex-col">
                  <span>{entry.label}</span>
                  {!entry.enabled && entry.reason ? (
                    <span className="text-xs text-muted-foreground">{entry.reason}</span>
                  ) : null}
                </div>
              </DropdownMenuItem>
            ))}
          </DropdownMenuGroup>
        </DropdownMenuContent>
      </DropdownMenu>
      <button type="button" onClick={onGuide}>
        Guide technique
      </button>
    </nav>
  );
}
