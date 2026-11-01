import { useEffect, useState } from 'react';
import { projectRecoveryOffers } from '../projectRecovery';
import type { Data } from '../workbench/types';

type Input = {
  native: boolean;
  error: string;
  recoveryPath: string;
  managedCreationInterrupted: boolean;
  data: Data | null;
  background: Parameters<typeof projectRecoveryOffers>[1];
};

/** Journal repair and creation recovery offered after a failed operation on a project path. */
export function useRecoveryOffers({
  native,
  error,
  recoveryPath,
  managedCreationInterrupted,
  data,
  background,
}: Input) {
  const [repairOffer, setRepairOffer] = useState<Data | null>(null);
  const [creationOffer, setCreationOffer] = useState<Data | null>(null);
  useEffect(() => {
    if (
      !native ||
      !error ||
      !recoveryPath ||
      managedCreationInterrupted ||
      (data?.path === recoveryPath && data?.journal_recovery)
    ) {
      setRepairOffer(null);
      setCreationOffer(null);
      return;
    }
    let current = true;
    setRepairOffer(null);
    setCreationOffer(null);
    projectRecoveryOffers(recoveryPath, background, () => current, data?.path).then(({ repair, creation }) => {
      if (!current) return;
      setRepairOffer(repair);
      setCreationOffer(creation);
    });
    return () => {
      current = false;
    };
  }, [native, error, recoveryPath, managedCreationInterrupted, data?.path, data?.journal_recovery, background]);
  return { repairOffer, creationOffer };
}
