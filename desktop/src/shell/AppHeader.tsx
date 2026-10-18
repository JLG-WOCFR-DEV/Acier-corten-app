import { ActionIcon } from '../ActionIcon';
import { DISPLAY_SCALES } from '../displayScale';
import { saveStatusLabel, type ShellAction } from '../shellFrame';

type AppHeaderProps = {
  projectName: string | undefined;
  hasProject: boolean;
  unsaved: boolean;
  primary: ShellAction;
  onCommand: (id: string) => void;
  themePreference: string;
  chooseTheme: (value: string) => void;
  displayScale: number;
  chooseScale: (value: string) => void;
  displayScaleIssue: string;
  previewBanner: boolean;
};

/** Top bar: project name and save state, primary action, theme and interface size; then the window notices. */
export function AppHeader({
  projectName,
  hasProject,
  unsaved,
  primary,
  onCommand,
  themePreference,
  chooseTheme,
  displayScale,
  chooseScale,
  displayScaleIssue,
  previewBanner,
}: AppHeaderProps) {
  return (
    <>
      <header
        className="topbar"
        data-shell="f04"
        data-save-state={hasProject ? (unsaved ? 'unsaved' : 'saved') : 'empty'}
        data-primary={primary.id}
      >
        <div className="brand">
          <span className="brand-mark">AC</span>
          <div>
            ACIER CORTEN<small>ATELIER</small>
          </div>
        </div>
        <div className="project-title">
          {projectName ?? 'Votre prochain panneau'}
          <small className="project-save">{saveStatusLabel(hasProject, unsaved)}</small>
        </div>
        <button
          className="primary shell-primary"
          disabled={!primary.enabled}
          aria-describedby={primary.reason ? 'shell-primary-reason' : undefined}
          onClick={() => onCommand(primary.id)}
        >
          <ActionIcon
            name={
              primary.id === 'export-cutting-package'
                ? 'download'
                : primary.id === 'go-cutting' || primary.id === 'go-dossier'
                  ? 'next'
                  : primary.id === 'create-project'
                    ? 'library'
                    : primary.id === 'open-project'
                      ? 'open'
                      : primary.id === 'save-config'
                        ? 'save'
                        : primary.id === 'calculate'
                          ? 'play'
                          : 'check'
            }
          />
          {primary.label}
        </button>
        {primary.reason && (
          <span id="shell-primary-reason" className="shell-reason" role="note">
            {primary.reason}
          </span>
        )}
        <label className="theme-choice">
          Thème
          <select aria-label="Thème" value={themePreference} onChange={(event) => chooseTheme(event.target.value)}>
            <option value="system">Système</option>
            <option value="light">Clair</option>
            <option value="dark">Sombre</option>
          </select>
        </label>
        <label className="display-choice">
          HDPI
          <select
            aria-label="Taille de l’interface (HDPI)"
            value={String(displayScale)}
            onChange={(event) => chooseScale(event.target.value)}
          >
            {DISPLAY_SCALES.map((scale) => (
              <option key={scale} value={String(scale)}>
                {Math.round(scale * 100)} %
              </option>
            ))}
          </select>
        </label>
      </header>
      {displayScaleIssue && (
        <p className="display-scale-notice" role="status">
          {displayScaleIssue}
        </p>
      )}
      {previewBanner && (
        <div className="preview-banner">
          Mode découverte · explorez les motifs et le projet de démonstration. Le calcul et l’enregistrement nécessitent
          l’application installée.
        </div>
      )}
    </>
  );
}
