import type { SitePhoto } from '../situation.ts';

/** Longest side kept: sharp behind a large view, and within every graphics card's texture limit. */
const PHOTO_SIDE = 2560;
const PHOTO_BYTES = 40 * 1024 * 1024;

/** What a project shows in its site, for the session: the photo never reaches the project nor the preferences. */
export type SituationSession = { open: boolean; shadow: boolean; photo?: SitePhoto };
let kept: { project: string; session: SituationSession } | undefined;
export const situationSession = (project: string): SituationSession =>
  kept?.project === project ? kept.session : { open: false, shadow: false };
/** Keeps the session of one project; the picture it replaces is dropped. */
export function keepSituation(project: string, session: SituationSession) {
  kept = { project, session };
}

let photos = 0;
/** Reads a local picture, upright and reduced. Drawing it again leaves the file's metadata (place, date) behind. */
export async function readSitePhoto(file: File): Promise<SitePhoto> {
  if (!file.type.startsWith('image/')) throw Error('Choisissez une image JPEG, PNG ou WebP.');
  if (file.size > PHOTO_BYTES) throw Error('Photo trop lourde : 40 Mo au plus.');
  const picture = await createImageBitmap(file, { imageOrientation: 'from-image' }).catch(() => {
    throw Error('Photo illisible. Essayez une image JPEG, PNG ou WebP.');
  });
  const reduce = Math.min(1, PHOTO_SIDE / Math.max(picture.width, picture.height)),
    image = document.createElement('canvas');
  image.width = Math.max(1, Math.round(picture.width * reduce));
  image.height = Math.max(1, Math.round(picture.height * reduce));
  const context = image.getContext('2d');
  if (!context) throw Error('Photo illisible : mémoire insuffisante.');
  context.drawImage(picture, 0, 0, image.width, image.height);
  picture.close();
  return { id: `photo-${++photos}`, name: file.name, image, width: image.width, height: image.height };
}
