import { preferencesStorage } from './services/preferencesStore';
import { Fragment, useEffect, useRef, useState } from 'react';
import { errorMessage } from './actionableError';
import {
  clearNameDraft,
  nameDraftKey,
  nameDraftStatus,
  readNameDraft,
  sameNames,
  storedNames,
  validNames,
  writeNameDraft,
  type NameValues,
} from './variantNameDraft';

type Data = Record<string, any>;
export default function VariantNames({
  study,
  path,
  disabled,
  perform,
  onCopy,
}: {
  study: Data;
  path: string;
  disabled: boolean;
  perform: (payload: Data) => Promise<Data | undefined>;
  onCopy: (id: string) => void;
}) {
  disabled = disabled || !!study.identity?.read_error;
  const key = nameDraftKey(path, study.id),
    saved = storedNames(study);
  const [initial] = useState(() => {
    let raw: string | null = null;
    try {
      raw = preferencesStorage.getItem(key);
      return { raw, copy: readNameDraft(raw, study.id), issue: '' };
    } catch (error) {
      return { raw, copy: null, issue: 'Récupération des noms : ' + errorMessage(error) };
    }
  });
  const raw = useRef(initial.raw),
    alive = useRef(true),
    nameInput = useRef<HTMLInputElement>(null),
    focusAfterRecovery = useRef(false);
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
    };
  }, []);
  const [values, setValues] = useState(saved),
    [pending, setPending] = useState(() =>
      initial.copy && nameDraftStatus(initial.copy, study) !== 'applied' ? initial.copy : null,
    );
  const [invalidCopy, setInvalidCopy] = useState(!!initial.raw && !initial.copy),
    [issue, setIssue] = useState(initial.issue);
  const dirty = !sameNames(values, saved),
    waiting = !!pending || invalidCopy,
    locked = disabled || waiting;
  useEffect(() => {
    if (!locked && focusAfterRecovery.current) {
      focusAfterRecovery.current = false;
      nameInput.current?.focus();
    }
  }, [locked, values]);
  function edit(next: NameValues) {
    setValues(next);
    try {
      raw.current = writeNameDraft(preferencesStorage, key, raw.current, study, next);
      setIssue('');
    } catch (error) {
      setIssue('Saisie non conservée : ' + errorMessage(error));
    }
  }
  function restore() {
    if (pending && nameDraftStatus(pending, study) === 'recoverable') {
      focusAfterRecovery.current = true;
      setValues(pending.values);
      setPending(null);
      setIssue('');
    }
  }
  function discard() {
    try {
      if (!clearNameDraft(preferencesStorage, key, raw.current))
        throw Error('La copie a changé dans une autre fenêtre ; rouvrez ce lot pour la consulter.');
      raw.current = null;
      focusAfterRecovery.current = true;
      setPending(null);
      setInvalidCopy(false);
      setValues(saved);
      setIssue('');
    } catch (error) {
      setIssue(errorMessage(error));
    }
  }
  async function save() {
    if (locked || !dirty || !validNames(values)) return;
    const submitted = values,
      submittedRaw = raw.current;
    const response = await perform({
      operation: 'rename_variant_study',
      path,
      study: study.id,
      expected_version: study.identity?.version ?? 0,
      names: submitted,
    });
    const updated =
      response?.path === path ? response.variant_studies?.find((row: Data) => row.id === study.id) : undefined;
    if (updated && sameNames(storedNames(updated), submitted)) {
      try {
        if (clearNameDraft(preferencesStorage, key, submittedRaw)) {
          raw.current = null;
          if (alive.current) setIssue('');
        }
      } catch (error) {
        if (alive.current) setIssue('Noms appliqués ; copie locale encore conservée : ' + errorMessage(error));
      }
    }
  }
  async function history(direction: number) {
    await perform({
      operation: 'variant_names_history',
      path,
      study: study.id,
      expected_version: study.identity?.version ?? 0,
      direction,
    });
  }
  async function copy() {
    const response = await perform({ operation: 'duplicate_variant_study', path, study: study.id });
    if (response?.variant_study_id) onCopy(response.variant_study_id);
  }
  return (
    <details className="variant-names">
      <summary>Nommer ou dupliquer ce lot</summary>
      {study.identity?.read_error && (
        <p role="alert">
          Noms conservés mais illisibles : {study.identity.read_error}. Les données mécaniques gardent leurs propres
          contrôles.
        </p>
      )}
      <p className="helper">
        Les noms sont enregistrés séparément du calcul. Annuler/rétablir agit uniquement sur les noms enregistrés. La
        copie reprend les entrées figées, sans résultats.
      </p>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          void save();
        }}
      >
        {waiting && (
          <section className="settings-recovery" aria-label="Récupération des noms">
            <p role="status">
              {pending
                ? nameDraftStatus(pending, study) === 'recoverable'
                  ? 'Une saisie de noms est à récupérer.'
                  : 'Les noms enregistrés ont changé. La copie précédente est conservée ; elle ne sera pas appliquée automatiquement.'
                : 'Une copie locale illisible est conservée.'}
            </p>
            {pending && nameDraftStatus(pending, study) === 'recoverable' && (
              <button type="button" disabled={disabled} onClick={restore}>
                Restaurer la saisie des noms
              </button>
            )}
            <details>
              <summary>Voir la copie des noms</summary>
              {pending ? (
                <dl className="name-copy">
                  <dt>Nom du lot</dt>
                  <dd>{pending.values.name || '(champ vide)'}</dd>
                  {Object.entries(pending.values.variants).map(([index, name]) => (
                    <Fragment key={index}>
                      <dt>Variante {index}</dt>
                      <dd>{name || '(champ vide)'}</dd>
                    </Fragment>
                  ))}
                </dl>
              ) : (
                <pre>{initial.raw}</pre>
              )}
            </details>
            <button type="button" disabled={disabled} onClick={discard}>
              Écarter cette copie locale
            </button>
          </section>
        )}
        {issue && <p role="alert">{issue}</p>}
        <label className="field">
          <span>Nom du lot</span>
          <input
            ref={nameInput}
            maxLength={120}
            value={values.name}
            disabled={locked}
            onChange={(e) => edit({ ...values, name: e.target.value })}
          />
        </label>
        {study.variants.map((row: Data) => (
          <label className="field" key={row.index}>
            <span>Nom de la variante {row.thickness_mm} mm</span>
            <input
              maxLength={120}
              value={values.variants[String(row.index)]}
              disabled={locked}
              onChange={(e) =>
                edit({ ...values, variants: { ...values.variants, [String(row.index)]: e.target.value } })
              }
            />
          </label>
        ))}
        <p className="helper">
          {dirty
            ? 'Saisie non appliquée au projet. ' +
              (issue
                ? 'Sa récupération locale a échoué.'
                : 'Une copie de récupération est conservée dans cette application, même après changement d’onglet.')
            : 'Les noms affichés sont ceux enregistrés dans le projet.'}{' '}
          Cette copie locale ne fait pas partie de la sauvegarde ZIP.
        </p>
        <div className="issue-actions">
          <button disabled={locked || !dirty || !validNames(values)}>Appliquer les noms</button>
          {dirty && (
            <button type="button" disabled={disabled} onClick={discard}>
              Abandonner cette saisie
            </button>
          )}
          <button type="button" disabled={locked || dirty || !study.identity?.can_undo} onClick={() => history(-1)}>
            Annuler les noms
          </button>
          <button type="button" disabled={locked || dirty || !study.identity?.can_redo} onClick={() => history(1)}>
            Rétablir les noms
          </button>
        </div>
      </form>
      <button className="full" disabled={locked || dirty || study.execution_status === 'running'} onClick={copy}>
        Créer une copie indépendante · sans calcul
      </button>
    </details>
  );
}
