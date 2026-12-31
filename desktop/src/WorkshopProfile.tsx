import WorkshopStock from './WorkshopStock';
import OxymaxPublished from './OxymaxPublished';
import { isOxymax } from './oxymaxPublic';
import IssueNotice from './IssueNotice';
import { preferencesStorage } from './services/preferencesStore';
import { useEffect, useRef, useState } from 'react';
import { errorMessage, operationIssue } from './actionableError';
import {
  applyComfortPreset,
  changeWorkshopRule,
  changeWorkshopMeasurement,
  enableNumericWorkshop,
  enableScopedWorkshop,
  confirmForScope,
  scopeText,
  toReconfirm,
  numericWorkshopKeys,
  workshopFields,
  workshopInputsValid,
  workshopConfirmationMissing,
  readWorkshopDraft,
  reopenedRules,
  workshopDraftKey,
  type WorkshopState,
  type WorkshopProfile as Profile,
  type WorkshopRule,
} from './workshopForm';
import WorkshopMeasurementInput, {
  v4MeasurementKeys,
  v6MeasurementKeys,
  v7MeasurementKeys,
} from './WorkshopMeasurementInput';
import './workshopProfile.css';
import { ActionIcon, IconButton } from './ActionIcon';
import { LiveNotice } from './LiveNotice';
type Data = Record<string, any>;
export default function WorkshopProfile({
  path,
  perform,
  onClose,
  error,
  initialField = 'workshop',
}: {
  path: string;
  perform: (payload: Data) => Promise<Data | undefined>;
  onClose: () => void;
  error?: string;
  initialField?: 'material' | 'workshop';
}) {
  const dialog = useRef<HTMLDialogElement>(null),
    alive = useRef(true),
    raw = useRef<string | null>(null);
  const nameInput = useRef<HTMLInputElement>(null),
    returnToName = useRef(true);
  const materialInput = useRef<HTMLTextAreaElement>(null);
  const [saved, setSaved] = useState<WorkshopState | null>(null),
    [profile, setProfile] = useState<Profile | null>(null);
  const [pending, setPending] = useState<ReturnType<typeof readWorkshopDraft>>(null),
    [unreadable, setUnreadable] = useState(false);
  const [busy, setBusy] = useState(false),
    [issue, setIssue] = useState(''),
    [notice, setNotice] = useState('');
  const key = workshopDraftKey(path),
    dirty = !!saved && JSON.stringify(profile) !== JSON.stringify(saved.profile);
  useEffect(() => {
    alive.current = true;
    const previous = document.activeElement as HTMLElement | null;
    dialog.current?.showModal();
    void load();
    return () => {
      alive.current = false;
      dialog.current?.close();
      previous?.focus();
    };
  }, []);
  useEffect(() => {
    if (returnToName.current && !busy && !pending && !unreadable) {
      returnToName.current = false;
      (initialField === 'material' ? materialInput : nameInput).current?.focus();
    }
  }, [busy, pending, unreadable, profile]);
  async function load() {
    setBusy(true);
    setIssue('');
    const response = (await perform({ operation: 'load_workshop_profile', path })) as WorkshopState | undefined;
    if (!alive.current) return;
    if (response) {
      setSaved(response);
      setProfile(response.profile);
      setPending(null);
      setUnreadable(false);
      try {
        raw.current = preferencesStorage.getItem(key);
        const draft = readWorkshopDraft(raw.current, response.fields);
        if (draft && JSON.stringify(draft.profile) !== JSON.stringify(response.profile)) setPending(draft);
      } catch (e) {
        setUnreadable(true);
        setIssue(errorMessage(e));
      }
    } else setIssue('Profil non chargé. Le fichier existant reste conservé.');
    setBusy(false);
  }
  function edit(next: Profile) {
    setProfile(next);
    setNotice('');
    try {
      if (preferencesStorage.getItem(key) !== raw.current)
        throw Error('Une autre fenêtre a changé la copie locale. Votre saisie reste affichée.');
      const nextRaw = JSON.stringify({ base: saved!.etag, profile: next });
      preferencesStorage.setItem(key, nextRaw);
      raw.current = nextRaw;
      setIssue('');
    } catch (e) {
      setIssue('Copie de récupération non enregistrée : ' + errorMessage(e));
    }
  }
  function clearCopy() {
    if (preferencesStorage.getItem(key) !== raw.current)
      throw Error('Copie modifiée dans une autre fenêtre ; rechargez le profil.');
    preferencesStorage.removeItem(key);
    raw.current = null;
  }
  function discard() {
    try {
      clearCopy();
      setPending(null);
      setUnreadable(false);
      setProfile(saved!.profile);
      setIssue('');
    } catch (e) {
      setIssue(errorMessage(e));
    }
  }
  async function save() {
    if (!saved || !profile || busy || pending || unreadable || !workshopInputsValid(profile)) return;
    setBusy(true);
    setIssue('');
    setNotice('');
    const response = (await perform({ operation: 'save_workshop_profile', path, expected: saved.etag, profile })) as
      | (WorkshopState & { downgraded_stock_references?: string[] })
      | undefined;
    if (!alive.current) return;
    if (response) {
      returnToName.current = true;
      setSaved(response);
      setProfile(response.profile);
      const downgraded = response.downgraded_stock_references;
      const reopened = reopenedRules(saved.profile, response.profile);
      setNotice(
        downgraded?.length
          ? `Profil enregistré, mais la confirmation de stock a été ramenée à « Sur devis » pour : ${downgraded.join(', ')} (réanalysez le motif courant avant de confirmer la disponibilité pour cette commande).`
          : reopened > 0
            ? `Profil enregistré. Cet atelier n’a pas donné les confirmations du précédent : ${reopened} à refaire.`
            : 'Profil enregistré dans le projet. Il sera joint au prochain export de revue.',
      );
      try {
        clearCopy();
      } catch (e) {
        setIssue('Profil enregistré ; ancienne copie locale conservée : ' + errorMessage(e));
      }
    } else setIssue('Enregistrement refusé ou interrompu. Votre saisie est conservée ; rechargez en cas de conflit.');
    setBusy(false);
  }
  const locked = busy || !!pending || unreadable;
  const reopening = saved && profile ? reopenedRules(saved.profile, profile) : 0;
  const fields = saved && profile ? workshopFields(saved.fields, profile.schema_version) : {};
  return (
    <dialog
      ref={dialog}
      className="workshop-dialog"
      aria-labelledby="workshop-title"
      onCancel={(e) => {
        e.preventDefault();
        if (!busy) onClose();
      }}
    >
      <header>
        <div>
          <p className="eyebrow">DOSSIER DE REVUE</p>
          <h2 id="workshop-title">Profil atelier</h2>
        </div>
        <IconButton label="Fermer" icon="close" disabled={busy} onClick={onClose} />
      </header>
      <p>Règles déclarées pour la revue et le devis.</p>
      <details>
        <summary>Portée des confirmations</summary>
        <p>
          Les seuils chiffrés enregistrés (ponts, ouvertures, bords, formats, épaisseurs, densité) pilotent les
          contrôles géométriques. La matière du calcul mécanique et la validation atelier restent à confirmer
          séparément.
        </p>
      </details>
      {(!profile || isOxymax(profile.name)) && <OxymaxPublished />}
      {issue && (
        <IssueNotice
          alert
          issue={
            error
              ? operationIssue(error)
              : saved && issue.startsWith('Profil enregistré ;')
                ? {
                    title: 'Copie locale conservée',
                    consequence: 'Le profil a bien été enregistré.',
                    next: 'Gardez la copie jusqu’à la vérification du stockage.',
                    detail: issue,
                  }
                : operationIssue(issue)
          }
        />
      )}
      <LiveNotice>{notice}</LiveNotice>
      {!saved && (
        <button type="button" disabled={busy} onClick={() => void load()}>
          Recharger le profil
        </button>
      )}
      {saved && profile && (
        <>
          {(pending || unreadable) && (
            <section className="settings-recovery" aria-label="Récupération du profil atelier">
              <p>
                {pending?.base === saved.etag
                  ? 'Une saisie locale est à récupérer.'
                  : 'La copie locale est incompatible ou le profil enregistré a changé. Elle reste consultable.'}
              </p>
              <details>
                <summary>Consulter la copie locale</summary>
                <pre>{raw.current}</pre>
              </details>
              {pending?.base === saved.etag && (
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => {
                    returnToName.current = true;
                    setProfile(pending.profile);
                    setPending(null);
                    setIssue('');
                  }}
                >
                  Restaurer la saisie
                </button>
              )}
              <button type="button" disabled={busy} onClick={discard}>
                Écarter cette copie locale
              </button>
            </section>
          )}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void save();
            }}
          >
            <fieldset disabled={locked}>
              <label className="field">
                <span>Nom de l’atelier</span>
                <input
                  ref={nameInput}
                  maxLength={120}
                  value={profile.name}
                  onChange={(e) =>
                    edit({
                      ...profile,
                      name: e.target.value,
                      ...(profile.stock
                        ? { stock: profile.stock.map((row) => ({ ...row, availability: 'quote' as const })) }
                        : {}),
                      rules: Object.fromEntries(
                        Object.entries(profile.rules).map(([k, r]) => [k, { ...r, status: 'provisional' }]),
                      ),
                    })
                  }
                />
              </label>
              <p>
                {Object.values(profile.rules).filter((r) => r.status === 'confirmed').length}/
                {Object.keys(fields).length} confirmations déclarées · révision enregistrée {saved.profile.revision}
              </p>
              {reopening > 0 && (
                <p role="status">
                  Un autre atelier donne ses propres confirmations : {reopening} à refaire après l’enregistrement.
                </p>
              )}
              <WorkshopStock
                rows={profile.stock ?? []}
                onChange={(stock) => {
                  const upgraded = enableNumericWorkshop(profile);
                  edit({
                    ...upgraded,
                    schema_version: upgraded.schema_version >= 6 ? upgraded.schema_version : 5,
                    stock,
                  });
                }}
              />
              {profile.schema_version < 4 && (
                <>
                  <button type="button" disabled={locked} onClick={() => edit(enableNumericWorkshop(profile))}>
                    <ActionIcon name="measure" />
                    {profile.schema_version === 2
                      ? 'Renseigner les seuils chiffrés'
                      : 'Ajouter procédé, formats de tôle et facteurs k'}
                  </button>
                  <p className="helper">
                    {profile.schema_version === 2
                      ? 'Les confirmations des seuils seront à reprendre. '
                      : 'Les règles et confirmations actuelles sont conservées ; les rubriques nouvelles arrivent vides. '}
                    L’ancien profil restera dans l’historique après enregistrement.
                  </p>
                </>
              )}
              <button
                type="button"
                disabled={locked}
                onClick={() => {
                  const { profile: next, skipped } = applyComfortPreset(profile);
                  edit(next);
                  setNotice(
                    'Profil Confort 2 mm prérempli, à enregistrer. ' +
                      (skipped.length
                        ? `Règles confirmées laissées telles quelles : ${skipped.map((k) => workshopFields(saved.fields, 4)[k]).join(', ')}.`
                        : 'Toutes ses règles restent provisoires.'),
                  );
                }}
              >
                <ActionIcon name="fill" />
                Préremplir avec le profil Confort 2 mm
              </button>
              <p className="helper">
                Ponts 4 mm, ouvertures 3 mm, bordure 40 mm, rayon intérieur 1 mm et facteurs k 2 / 1,5 / 2 : marges de
                l’étude brise-vue du 26 octobre 2026, provisoires jusqu’à la confirmation de l’atelier. Les règles
                confirmées ne changent pas.
              </p>
              {profile.schema_version < 7 && (
                <>
                  <button
                    type="button"
                    disabled={locked}
                    onClick={() => {
                      const next = enableScopedWorkshop(profile);
                      edit(next);
                      setNotice(
                        'Rubriques du verdict et du placement ajoutées : à renseigner puis enregistrer.' +
                          (profile.rules.handling.status === 'confirmed' && next.rules.handling.status !== 'confirmed'
                            ? ' La manutention confirmée repasse provisoire tant que sa masse par personne n’est pas saisie.'
                            : '') +
                          (Object.values(next.rules).some((r) => r.status === 'confirmed')
                            ? ' Les confirmations déjà données sont à redonner pour cette tôle : leur portée n’était pas enregistrée.'
                            : ''),
                      );
                    }}
                  >
                    <ActionIcon name="fill" />
                    Ajouter les repères du verdict et le placement
                  </button>
                  <p className="helper">
                    Ponts longs, ajour global, masse de manutention, fentes, trait de coupe, voile et placement
                    deviennent des règles que l’atelier peut confirmer. Chaque confirmation retient la nuance,
                    l’épaisseur et le procédé pour lesquels elle est donnée. Sans ces règles, le verdict garde ses
                    repères provisoires.
                  </p>
                </>
              )}
              {Object.entries(fields).map(([key, label]) => {
                const row = profile.rules[key];
                const change = (field: keyof WorkshopRule, value: string) =>
                  edit(
                    field === 'status' && value === 'confirmed'
                      ? confirmForScope(profile, key, saved.scope)
                      : changeWorkshopRule(profile, key, field, value),
                  );
                const again = toReconfirm(saved, profile, key);
                const missing = workshopConfirmationMissing(profile, key);
                return (
                  <details
                    key={key}
                    className="workshop-rule"
                    open={initialField === 'material' && key === 'material' ? true : undefined}
                  >
                    <summary>
                      {label}
                      <span>
                        {again
                          ? 'À reconfirmer'
                          : row.status === 'confirmed'
                            ? 'Confirmation déclarée'
                            : row.value || row.measurement
                              ? 'Provisoire'
                              : 'À renseigner'}
                      </span>
                    </summary>
                    {((profile.schema_version >= 6 && v6MeasurementKeys.includes(key)) ||
                      (profile.schema_version >= 7 && v7MeasurementKeys.includes(key))) && (
                      <WorkshopMeasurementInput
                        field={key}
                        label={label}
                        measurement={row.measurement ?? null}
                        onChange={(measurement) => edit(changeWorkshopMeasurement(profile, key, measurement))}
                      />
                    )}
                    {profile.schema_version >= 4 && v4MeasurementKeys.includes(key) && (
                      <WorkshopMeasurementInput
                        field={key}
                        label={label}
                        measurement={row.measurement ?? null}
                        onChange={(measurement) => edit(changeWorkshopMeasurement(profile, key, measurement))}
                      />
                    )}
                    {profile.schema_version >= 3 &&
                      numericWorkshopKeys.includes(key) &&
                      (key === 'thicknesses' ? (
                        <div className="form-pair">
                          {(['minimum', 'maximum'] as const).map((bound) => (
                            <label className="field" key={bound}>
                              <span>Épaisseur {bound === 'minimum' ? 'minimale' : 'maximale'} (mm)</span>
                              <input
                                type="number"
                                step="any"
                                min="0"
                                value={
                                  row.measurement && 'minimum' in row.measurement ? (row.measurement[bound] ?? '') : ''
                                }
                                onChange={(e) => {
                                  const old =
                                    row.measurement && 'minimum' in row.measurement
                                      ? row.measurement
                                      : { unit: 'mm' as const, minimum: null, maximum: null };
                                  edit(
                                    changeWorkshopMeasurement(profile, key, {
                                      ...old,
                                      [bound]: e.target.value === '' ? null : e.target.valueAsNumber,
                                    }),
                                  );
                                }}
                              />
                            </label>
                          ))}
                        </div>
                      ) : (
                        <label className="field">
                          <span>
                            {key === 'tolerance' ? 'Tolérance déclarée' : 'Minimum déclaré'} (mm) — {label}
                          </span>
                          <input
                            type="number"
                            step="any"
                            min="0"
                            value={row.measurement && 'value' in row.measurement ? row.measurement.value : ''}
                            onChange={(e) =>
                              edit(
                                changeWorkshopMeasurement(
                                  profile,
                                  key,
                                  e.target.value === '' ? null : { unit: 'mm', value: e.target.valueAsNumber },
                                ),
                              )
                            }
                          />
                        </label>
                      ))}
                    <label className="field">
                      <span>Valeur et domaine — {label}</span>
                      <textarea
                        ref={key === 'material' ? materialInput : undefined}
                        rows={3}
                        maxLength={2000}
                        value={row.value}
                        onChange={(e) => change('value', e.target.value)}
                      />
                    </label>
                    <label className="field">
                      <span>Source — {label}</span>
                      <input
                        maxLength={1000}
                        value={row.source}
                        placeholder="Document, référence ou échange identifié"
                        onChange={(e) => change('source', e.target.value)}
                      />
                    </label>
                    <div className="form-pair">
                      <label className="field">
                        <span>Date de la source — {label}</span>
                        <input type="date" value={row.date} onChange={(e) => change('date', e.target.value)} />
                      </label>
                      <label className="field">
                        <span>Confirmée par — {label}</span>
                        <input
                          maxLength={120}
                          value={row.confirmed_by}
                          onChange={(e) => change('confirmed_by', e.target.value)}
                        />
                      </label>
                    </div>
                    <label className="field">
                      <span>Statut — {label}</span>
                      <select value={row.status} onChange={(e) => change('status', e.target.value)}>
                        <option value="provisional">Provisoire</option>
                        <option value="confirmed" disabled={missing.length > 0}>
                          Confirmation déclarée par l’atelier
                        </option>
                      </select>
                    </label>
                    {row.status === 'confirmed' && row.domain && (
                      <p className="helper">Confirmée pour : {scopeText(row.domain)}.</p>
                    )}
                    {again && saved.scope && (
                      <>
                        <p className="helper">
                          {row.domain ? '' : 'La tôle de cette confirmation n’a pas été enregistrée. '}
                          Ce projet demande {scopeText(saved.scope)}. La valeur reste appliquée, comme repère
                          provisoire.
                        </p>
                        <button type="button" onClick={() => edit(confirmForScope(profile, key, saved.scope))}>
                          <ActionIcon name="check" />
                          L’atelier la confirme pour ce projet
                        </button>
                      </>
                    )}
                    {row.status !== 'confirmed' && missing.length > 0 && (
                      <p className="helper">Pour la confirmer, renseignez : {missing.join(', ')}.</p>
                    )}
                    <p className="helper">Modifier une valeur ou sa provenance remet la règle en provisoire.</p>
                  </details>
                );
              })}
            </fieldset>
            <footer>
              <p className="helper">
                {dirty
                  ? 'Saisie non appliquée. La copie locale permet la reprise après fermeture, sauf erreur signalée. Elle ne fait pas partie du ZIP avant enregistrement.'
                  : 'Profil enregistré ; aucune modification en attente.'}
              </p>
              {!workshopInputsValid(profile) && (
                <p role="alert">Vérifiez les valeurs chiffrées, les formats de tôle et l’intervalle d’épaisseurs.</p>
              )}
              <button type="submit" className="primary" disabled={locked || !dirty || !workshopInputsValid(profile)}>
                <ActionIcon name="save" />
                Enregistrer le profil
              </button>
              <button type="button" disabled={busy} onClick={() => void load()}>
                Recharger la version enregistrée
              </button>
              {dirty && (
                <button type="button" disabled={busy} onClick={discard}>
                  Abandonner la saisie
                </button>
              )}
            </footer>
          </form>
        </>
      )}
    </dialog>
  );
}
