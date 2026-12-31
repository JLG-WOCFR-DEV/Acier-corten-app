import FrozenPlans from '../FrozenPlans';
import WorkshopDelivery from '../WorkshopDelivery';
import { dossierReadiness } from '../journeyMessages';
import { ActionIcon } from '../ActionIcon';
import type { CuttingReadiness } from '../cuttingReadiness';
import type { Data } from '../workbench/types';
import DossierQuantities from '../DossierQuantities';
import { lazy, Suspense, useCallback, useState } from 'react';
import DossierChoices from '../DossierChoices';
import ScreenBoundary from '../ScreenBoundary';
import DossierReview, { type DossierItem } from '../DossierReview';

const SupplierQuestions = lazy(() => import('../SupplierQuestions'));
const TrialCoupon = lazy(() => import('../TrialCoupon'));
const SheetLot = lazy(() => import('../SheetLot'));
const DecisionSheetPanel = lazy(() => import('../DecisionSheetPanel'));

export default function DossierView({
  data,
  settings,
  exportState,
  packagePanelsReady,
  packageQuantity,
  packageQuantityReady,
  packageQuantityInvalid = false,
  quantityIssue,
  setPackageQuantity,
  onCutting,
  onWorkshop,
  onBending,
  onMechanics,
  native,
  busy,
  unsaved = false,
  perform,
  onQuantityDraftChange = () => {},
}: {
  data: Data;
  settings: Data;
  exportState: CuttingReadiness;
  packagePanelsReady: boolean;
  packageQuantity: number;
  packageQuantityReady: boolean;
  packageQuantityInvalid?: boolean;
  quantityIssue: string;
  setPackageQuantity: (value: number) => void;
  onCutting: (panel?: number) => void;
  onWorkshop: (field?: 'material' | 'workshop') => void;
  onBending?: (panel: number) => void;
  onMechanics?: (panel: number) => void;
  native: boolean;
  busy: boolean;
  unsaved?: boolean;
  perform?: (payload: Data) => Promise<Data | undefined>;
  onQuantityDraftChange?: (dirty: boolean, invalid: boolean) => void;
}) {
  const [quantityDirty, setQuantityDirty] = useState(false);
  const [choicesDirty, setChoicesDirty] = useState(false);
  const quantityChanged = useCallback(
    (dirty: boolean, invalid: boolean) => {
      setQuantityDirty(dirty);
      onQuantityDraftChange(dirty, invalid);
    },
    [onQuantityDraftChange],
  );
  function locate(item: DossierItem) {
    if (item.action === 'cutting') onCutting(item.panel ?? undefined);
    else if (item.action === 'material' || item.action === 'workshop') onWorkshop(item.action);
    else if (item.action === 'bending') onBending?.(item.panel!);
    else if (item.action === 'mechanics') onMechanics?.(item.panel!);
    else {
      const element = document.getElementById(item.action === 'choices' ? 'dossier-choices' : 'dossier-quantities');
      element?.scrollIntoView({ block: 'center' });
      const target =
        item.action === 'choices'
          ? element?.querySelector<HTMLElement>('select')
          : element?.querySelectorAll<HTMLElement>('input')[Math.max(0, (item.panel ?? 1) - 1)];
      target?.focus();
    }
  }
  const readiness = dossierReadiness(
    exportState,
    packagePanelsReady,
    packageQuantityReady,
    data.panels?.reduce((sum: number, panel: Data) => sum + (panel.findings?.length ?? 0), 0) ?? 0,
    packageQuantityInvalid,
  );
  return (
    <section className="dossier-view" aria-labelledby="dossier-title" data-dossier="review-export">
      <header>
        <h2 id="dossier-title">Dossier atelier</h2>
        <p>Fichiers pour revue et devis.</p>
      </header>
      {data.decision_sheet && (
        <Suspense fallback={null}>
          <DecisionSheetPanel
            sheet={data.decision_sheet}
            onCutting={onCutting}
            onWorkshop={onWorkshop}
            onMechanics={onMechanics}
          />
        </Suspense>
      )}
      {perform && (
        <WorkshopDelivery
          key={'delivery-' + data.path}
          data={data}
          native={native}
          busy={busy}
          unsaved={unsaved || quantityDirty || choicesDirty}
          perform={perform}
        />
      )}
      {perform && native && (
        <ScreenBoundary shows={data.path + data.journal_context_sha256}>
          <Suspense fallback={null}>
            <SupplierQuestions
              key={'questions-' + data.path + data.journal_context_sha256}
              path={data.path}
              busy={busy}
              unsaved={unsaved}
              perform={perform}
              onWorkshop={() => onWorkshop('workshop')}
            />
            <TrialCoupon
              key={'coupon-' + data.path}
              path={data.path}
              revision={data.project.active_revision}
              coupons={data.project.coupons ?? []}
              photos={data.project.coupon_photos ?? []}
              busy={busy}
              unsaved={unsaved || !!data.project.dirty}
              perform={perform}
            />
            <SheetLot
              key={'lot-' + data.path}
              path={data.path}
              revision={data.project.active_revision}
              coupons={data.project.coupons ?? []}
              basis={JSON.stringify([data.dossier_inputs?.etag, data.project.mechanical])}
              quotes={data.project.supplier_quotes ?? []}
              quantitiesPending={quantityDirty}
              busy={busy}
              unsaved={unsaved || !!data.project.dirty}
              perform={perform}
            />
          </Suspense>
        </ScreenBoundary>
      )}
      <div className="dossier-grid">
        <section aria-labelledby="dossier-pieces-title">
          <h2 id="dossier-pieces-title">Vos panneaux</h2>
          <dl>
            <dt>Dimensions par panneau</dt>
            <dd>
              {settings.panel_width_mm} × {settings.panel_height_mm} mm
            </dd>
            <dt>Épaisseur</dt>
            <dd>{settings.thickness_mm} mm</dd>
            <dt>Panneaux</dt>
            <dd>{settings.panels}</dd>
          </dl>
          {data.dossier_inputs && perform ? (
            <DossierQuantities
              key={data.path}
              data={data}
              busy={busy}
              unsaved={unsaved}
              native={native}
              perform={perform}
              onDraftChange={quantityChanged}
            />
          ) : (
            <label className="field">
              <span>Quantité par panneau</span>
              <input
                type="number"
                min={1}
                max={999}
                step={1}
                value={Number.isFinite(packageQuantity) ? packageQuantity : ''}
                disabled={busy}
                onChange={(event) => setPackageQuantity(event.target.valueAsNumber)}
              />
            </label>
          )}
          {!data.dossier_inputs && !packageQuantityReady && <p role="alert">Saisissez un entier de 1 à 999.</p>}
          {!data.dossier_inputs && quantityIssue && <p role="alert">{quantityIssue}</p>}
          <button disabled={!native || busy} onClick={() => onWorkshop('workshop')}>
            <ActionIcon name="tools" />
            Profil atelier
          </button>
          {data.dossier_choices && perform && (
            <DossierChoices
              key={data.path}
              data={data}
              busy={busy}
              unsaved={unsaved}
              native={native}
              perform={perform}
              onDraftChange={setChoicesDirty}
            />
          )}
        </section>
        <section aria-labelledby="dossier-checks-title">
          <h2 id="dossier-checks-title">Avant la transmission</h2>
          {data.dossier_review && perform ? (
            <DossierReview
              data={data}
              busy={busy}
              native={native}
              unsaved={unsaved || quantityDirty || choicesDirty}
              perform={perform}
              onLocate={locate}
            />
          ) : (
            <>
              <div role="status" className="dossier-readiness">
                <span className={'badge ' + readiness.tone}>{readiness.title}</span>
                <p>{readiness.next}</p>
              </div>
              <ul>
                <li>
                  {packagePanelsReady ? 'Contours de tous les panneaux relus' : 'Contrôles des panneaux à terminer'}
                </li>
                <li>{data.cutting_review?.status === 'accepted' ? 'Découpe revue' : 'Découpe à revoir'}</li>
                <li>Dossier non validé</li>
              </ul>
            </>
          )}
          <button onClick={() => onCutting()}>
            <ActionIcon name="back" />
            Retour à la découpe
          </button>
          <details>
            <summary>Contenu et revues</summary>
            <ul>
              <li>Demande de devis (PDF)</li>
              <li>Demande de devis (JSON)</li>
              <li>Dessins des panneaux (DXF et SVG), plan coté et profil atelier</li>
            </ul>
            <p>
              Le ZIP contient les dessins relus, les quantités enregistrées et le profil atelier. Il sert à la revue et
              au devis. L’autorisation de fabrication reste à obtenir.
            </p>
            <p>Source : {data.project.source.original_name}</p>
          </details>
        </section>
      </div>
      {perform && (
        <>
          <details className="dossier-plan-details">
            <summary>Plans et versions</summary>
            <FrozenPlans
              key={data.path}
              data={data}
              native={native}
              busy={busy}
              unsaved={unsaved || quantityDirty || choicesDirty}
              perform={perform}
            />
          </details>
        </>
      )}
    </section>
  );
}
