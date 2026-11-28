import { solveNonlinearWeight, type NonlinearSettings, type RitzBasis } from './nonlinearWeight.ts';
import type { WeightModel } from './selfWeight.ts';

self.onmessage = (
  event: MessageEvent<{ model: WeightModel; panel: number; settings: NonlinearSettings; basis: RitzBasis }>,
) => {
  const { model, panel, settings, basis } = event.data;
  try {
    const result = solveNonlinearWeight(model, panel, settings, basis, (stage, load) =>
      self.postMessage({ type: 'progress', stage, load }),
    );
    self.postMessage({ type: 'result', result });
  } catch (error) {
    self.postMessage({
      type: 'error',
      message: error instanceof Error ? error.message : 'Calcul non linéaire interrompu.',
    });
  }
};
