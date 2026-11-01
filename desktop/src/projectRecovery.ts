import type { WorkerData } from './workerSession.ts';

type Read = (request: { operation: string; path: string }) => Promise<WorkerData>;
/** The native driver owns one request slot; recovery reads share it sequentially.
 * A published creation of the project already open (`openPath`) offers nothing: reopening it repairs nothing. */
export async function projectRecoveryOffers(path: string, read: Read, current: () => boolean, openPath?: string) {
  let repair: WorkerData | null = null;
  let creation: WorkerData | null = null;
  try {
    const value = await read({ operation: 'inspect_journal_recovery', path });
    if (value.recovery) repair = value;
  } catch {
    // An unreadable project can still have a valid external creation receipt.
  }
  if (repair || !current()) return { repair, creation };
  try {
    const value = await read({ operation: 'inspect_project_creation', path });
    if (value.creation && !(value.creation.state === 'published' && value.path === openPath)) creation = value;
  } catch {
    // Preserve the original operation error when no valid offer is available.
  }
  return { repair, creation };
}
