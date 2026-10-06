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
export type Setter<T> = Dispatch<SetStateAction<T>>;
