import { useRef, useState } from 'react';
import { ActionIcon } from './ActionIcon';
import { Dialog, DialogContent, DialogTitle } from './components/ui/dialog';
import type { CouponPhotoData, CouponPhotosData, CouponRecordData } from './services/contracts/trialCoupon';
import { openDialog } from './services/desktopService';
import type { Data } from './workbench/types';

type Seen = CouponPhotosData['photos'][number];
type Perform = (payload: Data) => Promise<Data | undefined>;
export type PickPhoto = () => Promise<string | null>;
const pickPhoto: PickPhoto = async () => {
  const chosen = await openDialog({
    multiple: false,
    title: 'Choisir une photo du coupon',
    filters: [{ name: 'Photo', extensions: ['jpg', 'jpeg', 'png', 'webp'] }],
  });
  return typeof chosen === 'string' ? chosen : null;
};
const today = () => new Date().toISOString().slice(0, 10);
const day = (value: string) => value.slice(0, 10).split('-').reverse().join('/');
const fileName = (path: string) => path.split(/[\\/]/).pop();
const shows = (photo: CouponPhotoData) =>
  photo.specimens.length ? `Éprouvettes ${photo.specimens.join(', ')}` : 'Coupon entier';
const TROUBLE = {
  missing: 'Fichier absent du projet. Retirez cette photo, puis joignez-la de nouveau si vous l’avez encore.',
  changed: 'Fichier modifié depuis son ajout : ce n’est plus la photo jointe. Elle n’est pas affichée.',
};

function AddPhoto({
  coupon,
  disabled,
  pick,
  add,
}: {
  coupon: CouponRecordData;
  disabled: boolean;
  pick: PickPhoto;
  add: (source: string, photo: Data) => Promise<boolean>;
}) {
  const [source, setSource] = useState(''),
    [date, setDate] = useState(today),
    [person, setPerson] = useState(''),
    [permission, setPermission] = useState(''),
    [caption, setCaption] = useState(''),
    [specimens, setSpecimens] = useState<string[]>([]),
    [issue, setIssue] = useState('');
  async function choose() {
    setIssue('');
    try {
      setSource((await pick()) ?? source);
    } catch {
      setIssue('Choix du fichier interrompu. Réessayez.');
    }
  }
  async function submit() {
    setIssue('');
    const note = { specimens, taken_on: date, person: person.trim(), permission: permission.trim() };
    if (await add(source, { ...note, caption: caption.trim() })) {
      setSource('');
      setCaption('');
      setSpecimens([]);
    } else setIssue('Photo non jointe. Votre saisie est conservée.');
  }
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        void submit();
      }}
    >
      <button type="button" disabled={disabled} onClick={() => void choose()}>
        <ActionIcon name="import" />
        {source ? 'Choisir une autre photo' : 'Joindre une photo'}
      </button>
      {source && (
        <>
          <p>{fileName(source)}</p>
          <div className="coupon-reading-head">
            <label>
              Prise le
              <input type="date" value={date} max={today()} required onChange={(e) => setDate(e.target.value)} />
            </label>
            <label>
              Prise par
              <input value={person} maxLength={120} required onChange={(e) => setPerson(e.target.value)} />
            </label>
            <label>
              Autorisation donnée par
              <input value={permission} maxLength={200} required onChange={(e) => setPermission(e.target.value)} />
            </label>
            <label>
              Légende (facultative)
              <input value={caption} maxLength={500} onChange={(e) => setCaption(e.target.value)} />
            </label>
          </div>
          <fieldset>
            <legend>Éprouvettes visibles</legend>
            <p className="helper">Ne cochez rien si la photo montre le coupon entier.</p>
            <div className="coupon-series">
              {coupon.specimens.map(({ id }) => (
                <label key={id}>
                  <input
                    type="checkbox"
                    checked={specimens.includes(id)}
                    onChange={(e) =>
                      setSpecimens(e.target.checked ? [...specimens, id] : specimens.filter((held) => held !== id))
                    }
                  />
                  {id}
                </label>
              ))}
            </div>
          </fieldset>
          <button type="submit" disabled={disabled}>
            <ActionIcon name="save" />
            Ajouter cette photo
          </button>
        </>
      )}
      {issue && <p role="alert">{issue}</p>}
    </form>
  );
}

/** Pictures of a cut coupon. They stay in the project folder and join no dossier. */
export default function CouponPhotos({
  path,
  coupon,
  photos,
  busy,
  unsaved,
  perform,
  pick = pickPhoto,
}: {
  path: string;
  coupon: CouponRecordData;
  photos: readonly CouponPhotoData[];
  busy: boolean;
  unsaved: boolean;
  perform: Perform;
  pick?: PickPhoto;
}) {
  const [seen, setSeen] = useState<readonly Seen[]>([]),
    [large, setLarge] = useState<{ photo: CouponPhotoData; image: string } | null>(null),
    [opened, setOpened] = useState(false),
    [leaving, setLeaving] = useState(''),
    [issue, setIssue] = useState('');
  // Reading a photo disables its button, which drops the focus: these say where to give it back.
  const opener = useRef<HTMLButtonElement | null>(null),
    heading = useRef<HTMLElement>(null);
  const mine = photos.filter((photo) => photo.coupon_id === coupon.id);
  const kept = mine.filter((photo) => !photo.withdrawn_utc);
  const withdrawn = mine.length - kept.length;
  const read = async (photo_id?: string) =>
    (await perform({
      operation: 'view_coupon_photos',
      path,
      coupon_id: coupon.id,
      ...(photo_id ? { photo_id } : {}),
    })) as CouponPhotosData | undefined;
  async function check() {
    setIssue('');
    const answer = await read();
    if (answer) setSeen(answer.photos);
    else setIssue('Photos non vérifiées. Réessayez.');
  }
  async function enlarge(photo: CouponPhotoData) {
    setIssue('');
    const row = (await read(photo.id))?.photos[0];
    if (row?.image) {
      setLarge({ photo, image: row.image });
      setOpened(true);
    } else if (row) setSeen((held) => held.map((old) => (old.id === row.id ? row : old)));
    else setIssue('Photo non affichée. Réessayez.');
  }
  async function withdraw(photo: CouponPhotoData) {
    setIssue('');
    setLeaving('');
    heading.current?.focus();
    if (!(await perform({ operation: 'withdraw_coupon_photo', path, photo_id: photo.id })))
      setIssue('Retrait non confirmé. Vérifiez les photos.');
  }
  return (
    <details
      className="coupon-photos"
      onToggle={(event) => {
        if (event.target === event.currentTarget && event.currentTarget.open && kept.length && !busy) void check();
      }}
    >
      <summary ref={heading}>Photos du coupon{kept.length > 0 && ` (${kept.length})`}</summary>
      <p className="helper">
        Les photos restent dans le dossier du projet, sur ce poste. Elles ne sont jointes à aucun dossier d’atelier ;
        une sauvegarde complète ou une copie du projet les contient. Une photo ne prouve aucune cote.
      </p>
      {kept.length > 0 && (
        <button type="button" disabled={busy} onClick={() => void check()}>
          <ActionIcon name="check" />
          Vérifier les photos
        </button>
      )}
      {issue && <p role="alert">{issue}</p>}
      <ul className="coupon-photo-list">
        {kept.map((photo) => {
          const row = seen.find((held) => held.id === photo.id);
          const name = photo.caption || shows(photo);
          return (
            <li key={photo.id}>
              {row?.image && (
                <button
                  type="button"
                  className="coupon-photo-open"
                  disabled={busy}
                  aria-label={`Agrandir : ${name}, ${day(photo.taken_on)}`}
                  onClick={(event) => {
                    opener.current = event.currentTarget;
                    void enlarge(photo);
                  }}
                >
                  <img src={row.image} alt="" />
                </button>
              )}
              {!row && <p className="helper">Pas encore vérifiée.</p>}
              {row && row.state !== 'ok' && <p className="coupon-photo-trouble">{TROUBLE[row.state]}</p>}
              <p>
                <strong>{shows(photo)}</strong>
                {photo.caption && <> · {photo.caption}</>}
              </p>
              <p className="helper">
                {day(photo.taken_on)}, {photo.person}. Autorisation : {photo.permission}. {photo.original_name}
              </p>
              {photo.has_location && (
                <p className="helper">
                  Ce fichier contient le lieu de la prise de vue. Pensez-y avant de le transmettre.
                </p>
              )}
              {leaving === photo.id ? (
                <div role="group" aria-label={`Retirer : ${name}`}>
                  <p>La copie du projet sera supprimée. Votre fichier d’origine et vos sauvegardes ne changent pas.</p>
                  <button type="button" disabled={busy || unsaved} onClick={() => void withdraw(photo)}>
                    <ActionIcon name="remove" />
                    Supprimer la copie
                  </button>{' '}
                  <button
                    type="button"
                    autoFocus
                    onClick={() => {
                      setLeaving('');
                      heading.current?.focus();
                    }}
                  >
                    Garder
                  </button>
                </div>
              ) : (
                <button
                  type="button"
                  disabled={busy || unsaved}
                  aria-label={`Retirer : ${name}, ${day(photo.taken_on)}`}
                  onClick={() => setLeaving(photo.id)}
                >
                  <ActionIcon name="remove" />
                  Retirer
                </button>
              )}
            </li>
          );
        })}
      </ul>
      {withdrawn > 0 && (
        <p className="helper">
          {withdrawn} photo{withdrawn > 1 ? 's retirées' : ' retirée'} : le fichier est supprimé, la trace de l’ajout
          est gardée.
        </p>
      )}
      <AddPhoto
        coupon={coupon}
        disabled={busy || unsaved}
        pick={pick}
        add={async (source, photo) => {
          const saved = await perform({
            operation: 'add_coupon_photo',
            path,
            coupon_id: coupon.id,
            expected_archive_sha256: coupon.archive_sha256,
            source,
            photo,
          });
          if (saved) await check();
          return !!saved;
        }}
      />
      <Dialog open={opened} onOpenChange={setOpened}>
        {large && (
          <DialogContent finalFocus={opener} className="max-h-11/12 w-11/12 overflow-y-auto sm:max-w-270">
            <DialogTitle>{large.photo.caption || shows(large.photo)}</DialogTitle>
            <img
              className="coupon-photo-large"
              src={large.image}
              alt={`Photo du ${day(large.photo.taken_on)}. ${shows(large.photo)}.`}
            />
          </DialogContent>
        )}
      </Dialog>
    </details>
  );
}
