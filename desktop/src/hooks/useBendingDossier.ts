import { useMemo, useState } from 'react';
import { bendingBinding, type BendingProject } from '../bendingDossier';
import type { ViewData } from '../plateGeometry';
import type { BendSpec } from '../workshopBendingModel';
import { readStudyDraft, parseBendingStudy, studyStorageKey, type BendingStudy } from '../bendingStudy';
import { preferencesStorage } from '../services/preferencesStore';
import type { DossierInputData } from '../services/contracts/dossierInputs';
export function useBendingDossier(data: ViewData, project?: BendingProject) {
  const binding = bendingBinding(data, project),
    state = project?.snapshot.dossier_inputs as DossierInputData | undefined;
  const [base, setBase] = useState(() => ({
    path: project?.snapshot.path,
    etag: state?.etag,
    binding: JSON.stringify(binding),
  }));
  const [pending, setPending] = useState(false),
    [issue, setIssue] = useState(''),
    [saved, setSaved] = useState(false);
  const local = useMemo(() => {
    const key = studyStorageKey(data);
    try {
      const raw = key ? preferencesStorage.getItem(key) : null;
      return { key, raw, study: raw ? readStudyDraft(raw) : null, issue: '' };
    } catch {
      return { key, raw: null, study: null, issue: 'Copie locale illisible ou inaccessible ; elle reste conservée.' };
    }
  }, [data.revision_id, data.panel, data.width_mm, data.height_mm, data.thickness_mm, data.current]);
  const conflicted =
    !!project &&
    (base.path !== project.snapshot.path || state?.etag !== base.etag || JSON.stringify(binding) !== base.binding);
  const locked =
    !project || !project.native || project.busy || project.unsaved || pending || !binding || !state || conflicted;
  async function save(spec: BendSpec, repeat: boolean, study: BendingStudy, migrate = false) {
    if (locked || !project || !binding || !state) return false;
    setPending(true);
    setIssue('');
    try {
      if (
        migrate &&
        (!local.study || !local.key || !local.raw || preferencesStorage.getItem(local.key) !== local.raw)
      ) {
        setIssue('La copie locale a changé. Aucune copie n’a été remplacée.');
        return false;
      }
      const chosen = parseBendingStudy(migrate ? local.study : study);
      const row = { ...binding, spec: { ...spec }, repeat, study: chosen };
      const inputs = {
        ...structuredClone(state.inputs),
        bending: [
          ...state.inputs.bending.filter((old) => old.panel !== row.panel || old.revision_id !== row.revision_id),
          row,
        ],
      };
      const result = await project.perform({
        operation: 'save_dossier_inputs',
        path: base.path,
        expected_dossier_sha256: base.etag,
        inputs,
        ...(migrate ? { local_copy: { kind: 'bending', panel: binding.panel, key: local.key, raw: local.raw } } : {}),
      });
      if (!result) {
        setIssue('Pliage non enregistré. Votre saisie reste affichée.');
        return false;
      }
      setBase({ ...base, etag: result.etag });
      setSaved(true);
      return true;
    } catch {
      setIssue('Pliage non enregistré. Vérifiez les valeurs ; votre saisie reste affichée.');
      return false;
    } finally {
      setPending(false);
    }
  }
  return { local, pending, conflicted, locked, issue, saved, save, edited: () => setSaved(false) };
}
