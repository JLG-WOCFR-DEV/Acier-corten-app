import { replaceControlChars } from './textGuards.ts';
export const PROJECTS_FOLDER_KEY = 'oxypanel.projectsFolder';
export const DEFAULT_PROJECTS_SUBFOLDER = 'Acier Corten';
type Storage = { getItem: (key: string) => string | null; setItem: (key: string, value: string) => void };

export function loadProjectsFolder(storage: Storage) {
  try {
    return storage.getItem(PROJECTS_FOLDER_KEY) ?? '';
  } catch {
    return '';
  }
}
export function saveProjectsFolder(storage: Storage, folder: string) {
  try {
    storage.setItem(PROJECTS_FOLDER_KEY, folder);
  } catch {
    // The choice still applies to this session.
  }
}
const separator = (path: string) => (/^[A-Za-z]:\\|\\\\/.test(path) && !path.includes('/') ? '\\' : '/');
export function joinPath(parent: string, name: string) {
  const sep = separator(parent);
  return parent.replace(/[\\/]+$/, '') + sep + name;
}
/** Readable, filesystem-safe project folder name from the motif file and the creation time. */
export function projectName(source: string, now = new Date()) {
  const file = source.split(/[\\/]/).pop() ?? '';
  const stem =
    replaceControlChars(file.replace(/\.[^.]+$/, ''), '?')
      .replace(/[<>:"/\\|?*]+/g, ' ')
      .replace(/\s+/g, ' ')
      .trim()
      .replace(/^\.+/, '')
      .slice(0, 60) || 'Motif';
  const pad = (n: number) => String(n).padStart(2, '0');
  const stamp = `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())} ${pad(now.getHours())}h${pad(now.getMinutes())}-${pad(now.getSeconds())}`;
  return `${stem} ${stamp}`;
}
export const newProjectPath = (parent: string, source: string, now = new Date()) =>
  joinPath(parent, projectName(source, now));
export const defaultProjectsPath = (documents: string) => joinPath(documents, DEFAULT_PROJECTS_SUBFOLDER);
