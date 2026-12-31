import type { Data } from '../workbench/types';

type Startup = {
  perform: (payload: Data) => Promise<Data | undefined>;
  libraryRequest: () => Data | Promise<Data>;
  adoptLibrary: (library: Data) => void;
  initialProject: () => Promise<string | null>;
  refreshCapabilities: () => Promise<void>;
  /** False once the window that started has gone. */
  current: () => boolean;
};

/** Native start: the library, then the project asked for, then the machine diagnostic. The engine serves one
 * request at a time, and the diagnostic probes Gmsh and Docker for up to 15 s each: it comes last, so a slow
 * probe delays only the solver capabilities, not the project. It runs even when the opening fails. */
export async function startDesktop(start: Startup): Promise<void> {
  try {
    const library = await start.perform(await start.libraryRequest());
    if (!start.current()) return;
    if (library) start.adoptLibrary(library);
    const path = await start.initialProject();
    if (start.current() && path) await start.perform({ operation: 'open_project', path });
  } finally {
    if (start.current()) void start.refreshCapabilities();
  }
}
