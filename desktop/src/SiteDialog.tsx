import { useEffect, useRef, useState } from 'react';
import { ActionIcon, IconButton } from './ActionIcon';
import {
  DEFAULT_STIFFENER_PROFILE,
  DEFAULT_STIFFENER_SECTION,
  STIFFENER_PRESETS,
  stiffenerPresetIndex,
  designPressure,
  LATTICE_NOTE,
  fr,
  provisionalFields,
  SITE_DEFAULTS,
  SITE_FIELDS,
  SITE_SUPPORTS,
  siteIssue,
  withHorizontalStiffeners,
  withSupports,
  siteOf,
  type Site,
  type SiteSupports,
  type StiffenerSection,
} from './siteForm';
import './workshopProfile.css';

type Data = Record<string, any>;

/** « Site et pose » : wind, pressure coefficient, load factor, supports and deflection of the open project. */
const sectionLabels = {
  depth_mm: 'Profondeur, dans le sens du vent (mm)',
  breadth_mm: 'Largeur, dans le plan de la tôle (mm)',
  wall_mm: 'Épaisseur de paroi (mm)',
} as const;

/** Section of the traverse: a common profile, custom dimensions, or a label the app cannot check. */
function StiffenerFields({ site, setSite }: { site: Site; setSite: (site: Site) => void }) {
  const stiffeners = site.horizontal_stiffeners!;
  const section = stiffeners.section;
  const preset = stiffenerPresetIndex(section);
  const [custom, setCustom] = useState(!!section && preset < 0);
  const choice = !section ? 'none' : custom || preset < 0 ? 'custom' : String(preset);
  const sizes = (section ?? {}) as Partial<Record<keyof typeof sectionLabels, number>>;
  const dimensions = (Object.keys(sectionLabels) as (keyof typeof sectionLabels)[]).filter((key) => key in sizes);
  return (
    <>
      <label className="field">
        <span>Section de la traverse</span>
        <select
          value={choice}
          onChange={(e) => {
            const value = e.target.value;
            setCustom(value === 'custom');
            if (value === 'none') setSite(withHorizontalStiffeners(site, stiffeners.count, stiffeners.profile, null));
            else if (value === 'custom')
              setSite(
                withHorizontalStiffeners(
                  site,
                  stiffeners.count,
                  stiffeners.profile,
                  section ?? DEFAULT_STIFFENER_SECTION,
                ),
              );
            else {
              const chosen = STIFFENER_PRESETS[Number(value)];
              setSite(withHorizontalStiffeners(site, stiffeners.count, chosen.profile, chosen.section));
            }
          }}
        >
          {STIFFENER_PRESETS.map((item, index) => (
            <option key={item.profile} value={index}>
              {item.profile}
            </option>
          ))}
          <option value="custom">Autres dimensions</option>
          <option value="none">Sans section (non vérifiée, non comptée)</option>
        </select>
      </label>
      {section && choice === 'custom' && (
        <>
          <label className="field">
            <span>Forme</span>
            <select
              value={section.shape}
              onChange={(e) =>
                setSite(
                  withHorizontalStiffeners(
                    site,
                    stiffeners.count,
                    stiffeners.profile,
                    e.target.value === 'tube'
                      ? { shape: 'tube', depth_mm: section.depth_mm, breadth_mm: section.breadth_mm, wall_mm: 3 }
                      : { shape: 'flat', depth_mm: section.depth_mm, breadth_mm: section.breadth_mm },
                  ),
                )
              }
            >
              <option value="tube">Tube</option>
              <option value="flat">Plat</option>
            </select>
          </label>
          {dimensions.map((key) => (
            <label className="field" key={key}>
              <span>{sectionLabels[key]}</span>
              <input
                type="number"
                step="any"
                min="0"
                value={Number.isFinite(sizes[key]) ? sizes[key] : ''}
                onChange={(e) =>
                  setSite(
                    withHorizontalStiffeners(site, stiffeners.count, stiffeners.profile, {
                      ...section,
                      [key]: e.target.value === '' ? Number.NaN : e.target.valueAsNumber,
                    } as StiffenerSection),
                  )
                }
              />
            </label>
          ))}
        </>
      )}
      <label className="field">
        <span>Désignation de la traverse</span>
        <input
          type="text"
          maxLength={120}
          placeholder={DEFAULT_STIFFENER_PROFILE}
          value={stiffeners.profile}
          onChange={(e) => setSite(withHorizontalStiffeners(site, stiffeners.count, e.target.value))}
        />
      </label>
    </>
  );
}

export default function SiteDialog({
  data,
  native,
  busy,
  unsaved,
  perform,
  onClose,
}: {
  data: Data;
  native: boolean;
  busy: boolean;
  unsaved: boolean;
  perform: (payload: Data) => Promise<Data | undefined>;
  onClose: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const first = useRef<HTMLInputElement>(null);
  const stored = siteOf(data.project);
  const [site, setSite] = useState<Site>(stored);
  const [notice, setNotice] = useState('');
  const [saving, setSaving] = useState(false);
  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null;
    dialog.current?.showModal();
    first.current?.focus();
    return () => {
      dialog.current?.close();
      previous?.focus();
    };
  }, []);
  const panelHeight: number = data.project.settings.panel_height_mm;
  const issue = siteIssue(site, panelHeight);
  const dirty = JSON.stringify(site) !== JSON.stringify(stored);
  const provisional = provisionalFields(site);
  const blocked = !native
    ? 'Aperçu : l’enregistrement se fait dans l’application installée.'
    : unsaved
      ? 'Enregistrez ou abandonnez d’abord les paramètres modifiés.'
      : '';
  async function save() {
    if (issue || blocked || busy || saving || !dirty) return;
    setSaving(true);
    setNotice('');
    const response = await perform({
      operation: 'configure',
      path: data.path,
      settings: data.project.settings,
      mechanical: data.project.mechanical,
      raster: data.project.raster,
      site: {
        ...site,
        source: site.source.trim(),
        ...(site.horizontal_stiffeners
          ? {
              horizontal_stiffeners: {
                count: site.horizontal_stiffeners.count,
                profile: site.horizontal_stiffeners.profile.trim(),
                ...(site.horizontal_stiffeners.section ? { section: site.horizontal_stiffeners.section } : {}),
              },
            }
          : {}),
      },
    });
    setSaving(false);
    if (response) setNotice('Site et pose enregistrés. Relancez l’analyse : les indicateurs de tenue en dépendent.');
  }
  const number = (key: (typeof SITE_FIELDS)[number]['key'], value: string) =>
    setSite({ ...site, [key]: value === '' ? NaN : Number(value) });
  return (
    <dialog
      ref={dialog}
      className="workshop-dialog site-dialog"
      aria-labelledby="site-title"
      onCancel={(e) => {
        e.preventDefault();
        if (!saving) onClose();
      }}
    >
      <header>
        <div>
          <p className="eyebrow">INDICATEURS DE TENUE</p>
          <h2 id="site-title">Site et pose</h2>
        </div>
        <IconButton label="Fermer" icon="close" disabled={saving} onClick={onClose} />
      </header>
      <p>
        Le vent de calcul vaut vent × cp_net × γ ; il juge la contrainte entre les appuis déclarés. Ces valeurs ne
        remplacent pas une étude du site.
      </p>
      {notice && <p role="status">{notice}</p>}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          void save();
        }}
      >
        <fieldset disabled={saving}>
          {SITE_FIELDS.map((field, i) => (
            <label className="field" key={field.key}>
              <span>
                {field.label}
                {field.unit ? ` (${field.unit})` : ''}
              </span>
              <input
                ref={i === 0 ? first : undefined}
                type="number"
                step="any"
                min={field.min}
                max={field.max}
                value={Number.isFinite(site[field.key]) ? site[field.key] : ''}
                onChange={(e) => number(field.key, e.target.value)}
              />
              <small className="helper">{field.cite}</small>
            </label>
          ))}
          <label className="field">
            <span>Appuis</span>
            <select value={site.supports} onChange={(e) => setSite(withSupports(site, e.target.value as SiteSupports))}>
              {SITE_SUPPORTS.map(([id, label]) => (
                <option key={id} value={id}>
                  {label}
                </option>
              ))}
            </select>
            <small className="helper">
              Défaut provisoire : deux poteaux. Les pattes sont assimilées à un appui continu ; l’effort par patte est
              publié. Planté au sol : le panneau est une console encastrée à la profondeur indiquée, sol supposé
              indéformable.
            </small>
          </label>
          {site.supports === 'posts_with_brackets' && (
            <label className="field">
              <span>Pattes par bord</span>
              <input
                type="number"
                min={2}
                max={12}
                step={1}
                value={site.brackets_per_edge ?? ''}
                onChange={(e) =>
                  setSite({ ...site, brackets_per_edge: e.target.value === '' ? null : Number(e.target.value) })
                }
              />
            </label>
          )}
          {site.supports === 'ground_stakes' && (
            <label className="field">
              <span>Profondeur plantée (mm)</span>
              <input
                type="number"
                min={50}
                max={1000}
                step={10}
                value={site.embedment_mm ?? ''}
                onChange={(e) =>
                  setSite({ ...site, embedment_mm: e.target.value === '' ? Number.NaN : Number(e.target.value) })
                }
              />
              <small className="helper">
                Mesurée depuis le bord bas du panneau : la pique enterrée, sous les {fr(panelHeight)} mm de sa hauteur.
              </small>
            </label>
          )}
          {site.supports !== 'ground_stakes' && (
            <>
              <label className="field">
                <span>Traverses horizontales (raidisseurs)</span>
                <select
                  value={site.horizontal_stiffeners?.count ?? 0}
                  onChange={(e) => setSite(withHorizontalStiffeners(site, Number(e.target.value)))}
                >
                  <option value={0}>Aucune traverse</option>
                  <option value={1}>1 traverse (mi-hauteur)</option>
                  <option value={2}>2 traverses (aux tiers)</option>
                  <option value={3}>3 traverses (aux quarts)</option>
                </select>
                <small className="helper">
                  Divise la portée verticale en sous-panneaux égaux (liaison sans jeu supposée ; indicateur poutre
                  provisoire, à confirmer par calcul coque et serrurerie). La traverse est d’abord vérifiée comme une
                  poutre entre ses fixations : trop souple ou sans section, elle n’est pas comptée comme appui.
                </small>
              </label>
              {site.horizontal_stiffeners && <StiffenerFields site={site} setSite={setSite} />}
            </>
          )}
          <label className="field">
            <span>Source des valeurs du site</span>
            <textarea
              rows={2}
              maxLength={1000}
              value={site.source}
              placeholder="Étude de vent, carte EN 1991-1-4 du département, note du poseur…"
              onChange={(e) => setSite({ ...site, source: e.target.value })}
            />
          </label>
        </fieldset>
        <p className="site-summary" aria-live="polite">
          {issue ||
            `Vent de calcul d’un panneau presque plein : ${fr(site.wind_pressure_kN_m2)} × ${fr(site.cp_net)} × ${fr(
              site.load_factor,
            )} = ${fr(designPressure(site))} kN/m². ${LATTICE_NOTE}`}
        </p>
        {!issue && provisional.length > 0 && (
          <p className="helper">Valeurs provisoires (défaut sans source) : {provisional.join(', ')}.</p>
        )}
        <footer>
          {blocked && <p className="helper">{blocked}</p>}
          <button type="submit" className="primary" disabled={!!issue || !!blocked || busy || saving || !dirty}>
            <ActionIcon name="save" />
            Enregistrer le site
          </button>
          <button
            type="button"
            disabled={saving || JSON.stringify(site) === JSON.stringify(SITE_DEFAULTS)}
            onClick={() => setSite({ ...SITE_DEFAULTS })}
          >
            Revenir aux valeurs provisoires
          </button>
          {dirty && (
            <button type="button" disabled={saving} onClick={() => setSite(stored)}>
              Abandonner la saisie
            </button>
          )}
        </footer>
      </form>
    </dialog>
  );
}
