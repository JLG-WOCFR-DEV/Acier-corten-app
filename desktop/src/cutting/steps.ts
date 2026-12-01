import type { RefObject } from 'react';
import type { CuttingCheck, LocalDesign } from '../cuttingPrompt';
export type StepProps = {
  stepTitle: RefObject<HTMLHeadingElement | null>;
  locked: boolean;
  native: boolean;
  issue: string;
  setStep: (step: 1 | 2 | 3) => void;
};
export type GenerationTrial = {
  key: string;
  candidates: (LocalDesign['candidates'][number] & { reason: string; check: CuttingCheck | null })[];
  failure: string | null;
};
