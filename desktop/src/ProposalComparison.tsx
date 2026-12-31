import { Dialog, DialogContent, DialogTitle } from './components/ui/dialog';
import ComparedValues from './ComparedValues';
import DrawingComparison from './DrawingComparison';
import { formatFindingsDelta } from './comparisonDisplay';
import type { ComparedRow } from './signedDelta';
import type { Data } from './workbench/types';

const PREVIEW = 'Dessin analysé et aperçu de la correction';
/** Values of one geometric analysis before and after: same thickness, same material, same limits. */
export function proposalRows(proposal: Data): ComparedRow[] {
  const { before, after } = proposal;
  const both = (read: (analysis: Data) => number | null | undefined) => ({
    a: read(before) ?? null,
    b: read(after) ?? null,
  });
  return [
    {
      label: 'Masse',
      unit: 'kg',
      ...both((x) => x.metrics.mass_kg),
      origin: 'Surface du dessin × épaisseur × masse volumique',
    },
    {
      label: 'Métal de face',
      unit: '%',
      deltaUnit: 'point',
      ...both((x) => 100 - x.metrics.open_area_percent),
      origin: PREVIEW,
    },
    { label: 'Longueur de coupe', unit: 'm', ...both((x) => x.metrics.cut_length_mm / 1000), origin: PREVIEW },
    { label: 'Contours de coupe fermés', ...both((x) => x.metrics.closed_cut_contours), origin: PREVIEW },
    {
      label: 'Métal ajouté',
      unit: 'mm²',
      digits: 3,
      a: 0,
      b: proposal.added_metal_mm2,
      origin: 'Différence des deux dessins',
    },
    {
      label: 'Métal retiré',
      unit: 'mm²',
      digits: 3,
      a: 0,
      b: proposal.removed_metal_mm2,
      origin: 'Différence des deux dessins',
    },
    {
      label: 'Constats',
      ...both((x) => x.findings.length),
      words: formatFindingsDelta,
      origin: 'Contrôles géométriques, seuils du projet',
    },
  ];
}

/** The proposal beside the drawing it changes. Nothing is applied here. */
export default function ProposalComparison({
  proposal,
  svg,
  width,
  height,
  panel,
  onClose,
}: {
  proposal: Data;
  svg: string;
  width: number;
  height: number;
  panel: number;
  onClose: () => void;
}) {
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-h-11/12 w-11/12 overflow-y-auto sm:max-w-300">
        <DialogTitle>Avant et après la correction · panneau {panel}</DialogTitle>
        <DrawingComparison
          before={{ name: 'Avant', svg, width, height }}
          after={{ name: 'Après', svg: proposal.preview_svg, width, height }}
          change={proposal}
        />
        <ComparedValues caption="Mesures avant et après" names={['Avant', 'Après']} rows={proposalRows(proposal)} />
        <p className="helper">
          Avant : révision {proposal.base_revision}. Après : proposition non appliquée. Aucun calcul mécanique n’est
          comparé ici.
        </p>
      </DialogContent>
    </Dialog>
  );
}
