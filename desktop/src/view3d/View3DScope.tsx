import { useId } from 'react';
import { numericalLabel } from '../inspection';
import { supportNames } from '../loadOverlay';
import AssessmentCard, { assessmentTitle } from '../ModelAssessment';
import type { ViewData } from '../plateGeometry';
import { fieldNotice } from '../view3dChrome';
import { fmt } from './View3DStats';

export function View3DScope({ data, field, commonScale }: { data: ViewData; field: string; commonScale: boolean }) {
  const id = useId();
  const assessment = data.model_assessment;
  return (
    <>
      {assessment && assessment.status !== 'no_limit_detected' && (
        <strong className="view3d-warning">{assessmentTitle[assessment.status] ?? assessment.status}</strong>
      )}
      <button type="button" popoverTarget={id}>
        Hypothèses &amp; portée
      </button>
      <div id={id} role="dialog" aria-label="Hypothèses & portée" popover="auto" className="view3d-scope">
        <header>
          <h3>Hypothèses &amp; portée</h3>
          <button type="button" popoverTarget={id} popoverTargetAction="hide">
            Fermer
          </button>
        </header>
        <p className="view3d-note" role="status" data-field-notice="f09">
          {fieldNotice(data.kind, field)}
        </p>

        {data.kind === 'geometry' ? (
          <p>
            Tôle extrudée à son épaisseur réelle, évidements conservés. Lancez un calcul mécanique puis sélectionnez-le
            pour afficher les contraintes. Masse du métal seul, sans cadre ni fixations.
          </p>
        ) : (
          <>
            <h4>Calcul et déplacements</h4>
            <p className="view3d-note">
              {data.solver === 'ritz-von-karman-j2'
                ? 'Modèle réduit von Kármán · J2'
                : data.solver === 'aster'
                  ? 'Code_Aster'
                  : 'CalculiX'}{' '}
              ·{' '}
              {data.study_level ? `Niveau ${data.study_level} · convergence` : 'Calcul isolé · contrôles élémentaires'}{' '}
              : {numericalLabel(data.numerical_status)}. Déplacement maximal calculé : {fmt(data.max_displacement_mm)}{' '}
              mm. Vue interpolée sur les sommets, sans rotation des normales de coque.
            </p>
            <p className="view3d-note">
              {data.peak_normal &&
                (Math.abs(data.peak_normal.signed_mm) < 0.0005 ? (
                  'Flèche normale inférieure à 0,0005 mm. '
                ) : (
                  <>
                    Flèche normale extrême : {fmt(data.peak_normal.signed_mm)} mm à la position [
                    {data.peak_normal.position_mm.map(fmt).join(' ; ')}] mm (repère mécanique).{' '}
                  </>
                ))}
              Poids propre appliqué dans ce calcul [X, Y, Z] : [{data.self_weight_force_N?.map(fmt).join(' ; ')}] N. Le
              poids de référence affiché ne rajoute aucune charge au calcul.
            </p>
            <p className="view3d-note">
              Les couleurs indiquent des valeurs calculées, sans verdict de résistance. Les pics dépendent du maillage
              et des singularités ; qualification physique non évaluée.
            </p>

            <AssessmentCard value={assessment} />
            {field !== 'metal' && (
              <>
                <h4>Méthode et échelle</h4>
                {field === 'yield' ? (
                  <p>
                    Échelle fixe de 0 à 2, saturée au-delà ; maximum :{' '}
                    {fmt(data.model_assessment?.yield.ratio ?? undefined)}. Cette carte ne prédit pas des zones
                    plastifiées. {data.stress?.display_method}
                  </p>
                ) : (
                  <p>
                    {field === 'deflection'
                      ? (!commonScale
                          ? 'Échelle locale en millimètres réels.'
                          : 'Échelle commune aux deux motifs, en millimètres réels.') +
                        ' Les couleurs sont interpolées à partir des déplacements normaux aux sommets.'
                      : !commonScale
                        ? 'Échelle locale de cette variante.'
                        : `Échelle commune. Maximum calculé de cette variante : ${fmt(data.stress?.max_MPa)} MPa.`}{' '}
                    {field !== 'deflection' && data.stress?.display_method} Les chants restent en couleur métal.
                  </p>
                )}
              </>
            )}
            <h4>Appuis et charges</h4>
            {data.load_context?.status === 'available' ? (
              <>
                <p>
                  {supportNames[data.load_context.support]}.{' '}
                  {data.load_context.anchors.length > 0 && 'Points bleus : blocages supplémentaires dans le plan.'}
                </p>
                {data.load_context.anchors.map((a, i) => (
                  <p key={i}>
                    Blocage [{a.position_mm.map(fmt).join(' ; ')}] mm :{' '}
                    {a.dofs.map((d) => ['Ux', 'Uy', 'Uz', 'Rx', 'Ry', 'Rz'][d - 1]).join(', ')}.
                  </p>
                ))}
                <p>
                  Pression signée : {fmt(data.load_context.pressure_MPa)} MPa selon +Z, sur le métal restant. Résultante
                  : [{data.load_context.pressure_force_N.map(fmt).join(' ; ')}] N.
                </p>
                <p>
                  Poids propre appliqué : [{data.load_context.gravity_force_N.map(fmt).join(' ; ')}] N.{' '}
                  {data.load_context.gravity_force_N.every((v) => v === 0)
                    ? 'Aucune gravité appliquée.'
                    : 'Flèche noire : résultante distribuée, pas une force ponctuelle.'}
                </p>
                <p>
                  Symboles dans la référence non déformée, non coupés par le plan de lecture. Longueurs schématiques,
                  sans échelle de force. Ils ne suivent pas l’amplification de la déformée.
                </p>
              </>
            ) : (
              <p>
                {data.load_context?.status === 'unavailable'
                  ? data.load_context.reason
                  : 'Données historiques non disponibles.'}
              </p>
            )}
          </>
        )}
      </div>
    </>
  );
}
