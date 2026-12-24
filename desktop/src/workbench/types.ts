import type { Dispatch, SetStateAction } from 'react';
export type { WorkerData as Data } from '../workerSession';
export type CorrectionPoints = {
  x: number;
  y: number;
  x2: number;
  y2: number;
  width: number;
  radius: number;
  amount: number;
};
/** The window that makes a copy of the project: as it is, on another format, or over a row of panels. */
export type VariantDialog = boolean | 'format' | 'series';
export type Setter<T> = Dispatch<SetStateAction<T>>;
