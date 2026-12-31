/** Camera presets in plain words; the axis of each view stays in its tooltip. */
const PRESETS = [
  { view: 'iso', label: '3/4', title: undefined },
  { view: 'flat', label: 'À plat', title: 'Vue oblique avec la normale Z vers le haut' },
  { view: 'front', label: 'Face', title: 'Face avant (+Z)' },
  { view: 'back', label: 'Dos', title: 'Face arrière (−Z)' },
  { view: 'top', label: 'Dessus', title: 'Chant supérieur (+Y)' },
  { view: 'side', label: 'Côté', title: 'Chant latéral (+X)' },
] as const;

type Props = {
  aimed: string | null;
  disabled: boolean;
  projection: 'perspective' | 'orthographic';
  /** The view shown only exists in perspective. */
  perspectiveOnly?: boolean;
  onAim: (view: string) => void;
  onToggleProjection: () => void;
  onZoom: (factor: number) => void;
};

export function OrientationControls({
  aimed,
  disabled,
  projection,
  perspectiveOnly = false,
  onAim,
  onToggleProjection,
  onZoom,
}: Props) {
  return (
    <div role="group" aria-label="Orientation de la tôle">
      {PRESETS.map(({ view, label, title }) => (
        <button key={view} disabled={disabled} aria-pressed={aimed === view} onClick={() => onAim(view)} title={title}>
          {label}
        </button>
      ))}
      <button disabled={disabled || perspectiveOnly} onClick={onToggleProjection}>
        {projection === 'perspective' ? 'Ortho' : 'Perspective'}
      </button>
      <button disabled={disabled} aria-label="Zoom avant" onClick={() => onZoom(0.8)}>
        ＋
      </button>
      <button disabled={disabled} aria-label="Zoom arrière" onClick={() => onZoom(1.25)}>
        −
      </button>
    </div>
  );
}
