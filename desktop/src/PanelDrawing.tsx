import type { CSSProperties, ReactNode, Ref } from 'react';
import { number } from './workbench/display';
import { INITIAL_VIEWPORT, type DrawingViewport } from './drawingTools';

export default function PanelDrawing({
  width,
  height,
  tool,
  viewport = INITIAL_VIEWPORT,
  plate,
  interactive,
  aside,
  children,
}: {
  width: number;
  height: number;
  tool: string;
  viewport?: DrawingViewport;
  plate?: Ref<HTMLDivElement>;
  interactive?: boolean;
  /** Beside the plate, over the plan. */
  aside?: ReactNode;
  children: ReactNode;
}) {
  const transform = `translate(${viewport.panX}px, ${viewport.panY}px) scale(${viewport.zoom})`;
  return (
    <div
      className={'drawing' + (interactive ? ' is-viewport' : '')}
      data-drawing-tool={tool}
      data-drawing-zoom={viewport.zoom}
    >
      <div
        className="plate-frame"
        style={
          {
            '--plate-aspect': width / height,
            '--plate-zoom': viewport.zoom,
            '--plate-pan-x': `${viewport.panX}px`,
            '--plate-pan-y': `${viewport.panY}px`,
          } as CSSProperties
        }
      >
        <div className="dimension horizontal">{number(width)} mm</div>
        <div
          ref={plate}
          className={`plate${interactive ? ' drawing-viewport' : ''}`}
          style={
            {
              '--plate-transform': transform,
              '--correction-zoom': viewport.zoom,
            } as CSSProperties
          }
        >
          {children}
        </div>
        <div className="dimension vertical">{number(height)} mm</div>
      </div>
      <div className="axis">
        X → · Y ↓<br />
        <small>Repère du dessin</small>
      </div>
      {aside}
    </div>
  );
}
