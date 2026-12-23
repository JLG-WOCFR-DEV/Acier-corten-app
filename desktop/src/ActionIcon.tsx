import {
  ArrowLeft,
  ChevronRight,
  Copy,
  Crop,
  SquareDashed,
  RectangleHorizontal,
  Download,
  FileInput,
  Focus,
  FolderOpen,
  Layers,
  Library,
  MoveRight,
  Move,
  Maximize2,
  Minimize2,
  Hand,
  MousePointer2,
  Ruler,
  Link2,
  Undo2,
  Redo2,
  Pause,
  Pin,
  PinOff,
  Play,
  Plus,
  RotateCcw,
  Save,
  VectorSquare,
  ScanLine,
  Search,
  Sparkles,
  Trash2,
  Wrench,
  X,
  ZoomIn,
  ZoomOut,
} from 'lucide-react';
import { useCallback, useState, type ButtonHTMLAttributes } from 'react';
import { Button } from './components/ui/button';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from './components/ui/tooltip';
import './actionIcon.css';

const icons = {
  back: ArrowLeft,
  next: ChevronRight,
  copy: Copy,
  crop: Crop,
  straighten: VectorSquare,
  border: SquareDashed,
  format: RectangleHorizontal,
  download: Download,
  import: FileInput,
  frame: Focus,
  open: FolderOpen,
  library: Library,
  layers: Layers,
  tools: Wrench,
  pause: Pause,
  pin: Pin,
  unpin: PinOff,
  play: Play,
  create: Plus,
  reset: RotateCcw,
  save: Save,
  check: ScanLine,
  search: Search,
  prompt: Sparkles,
  remove: Trash2,
  close: X,
  zoomIn: ZoomIn,
  zoomOut: ZoomOut,
  moveRight: MoveRight,
  move: Move,
  fill: Maximize2,
  fit: Minimize2,
  select: MousePointer2,
  pan: Hand,
  measure: Ruler,
  bridge: Link2,
  undo: Undo2,
  redo: Redo2,
};
export type ActionIconName = keyof typeof icons;
/** Decorative library SVG: the button's text or accessible label names the action. */
export function ActionIcon({ name }: { name: ActionIconName }) {
  const Icon = icons[name];
  return <Icon className="action-icon size-4" data-action-icon={name} aria-hidden="true" focusable="false" />;
}

type IconButtonProps = Omit<ButtonHTMLAttributes<HTMLButtonElement>, 'children' | 'aria-label' | 'title' | 'type'> & {
  label: string;
  icon: ActionIconName;
  disabledReason?: string;
};
export function IconButton({ label, icon, disabledReason, ...props }: IconButtonProps) {
  const [container, setContainer] = useState<HTMLElement | null>(null);
  const ref = useCallback((node: HTMLButtonElement | null) => {
    setContainer(node?.closest('dialog') ?? null);
  }, []);
  // A body portal would sit behind a native dialog's top layer. Keep its tooltip
  // in that dialog, while non-modal buttons retain the default body portal.
  return (
    <TooltipProvider delay={250}>
      <Tooltip>
        <TooltipTrigger
          disabled={props.disabled && !disabledReason}
          render={
            <Button
              {...props}
              disabled={props.disabled && !disabledReason}
              aria-disabled={props.disabled || undefined}
              onClick={(event) => {
                if (props.disabled) event.preventDefault();
                else props.onClick?.(event);
              }}
              ref={ref}
              type="button"
              variant="outline"
              size="icon"
              data-compact-action=""
              aria-label={label}
            />
          }
        >
          <ActionIcon name={icon} />
        </TooltipTrigger>
        {/* Opening a dialog focuses its close button: a tooltip below would hide the control under it. */}
        <TooltipContent
          role="tooltip"
          container={container ?? undefined}
          side={icon === 'close' ? 'inline-start' : 'bottom'}
        >
          {disabledReason && props.disabled ? `${label} — ${disabledReason}` : label}
        </TooltipContent>
      </Tooltip>
    </TooltipProvider>
  );
}
