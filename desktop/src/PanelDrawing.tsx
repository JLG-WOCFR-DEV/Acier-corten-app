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
  children,
}: {
  width: number;
  height: number;
  tool: string;
  viewport?: DrawingViewport;
  plate?: Ref<HTMLDivElement>;
  interactive?: boolean;
  children: ReactNode;
}) {
  const transform = `translate(${viewport.panX}px, ${viewport.panY}px) scale(${viewport.zoom})`;
  return (
    <div className="drawing" data-drawing-tool={tool} data-drawing-zoom={viewport.zoom}>
      <div className="plate-frame" style={{ '--plate-aspect': width / height } as CSSProperties}>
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
    </div>
  );
}
