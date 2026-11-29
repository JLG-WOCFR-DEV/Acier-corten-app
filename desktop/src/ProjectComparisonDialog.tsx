import type { ComponentProps } from 'react';
import { Dialog, DialogContent, DialogTitle, DialogDescription } from './components/ui/dialog';
import ProjectResultsComparison from './ProjectResultsComparison';
export default function ProjectComparisonDialog({
  onClose,
  ...props
}: ComponentProps<typeof ProjectResultsComparison> & { onClose: () => void }) {
  return (
    <Dialog
      open
      onOpenChange={(open) => {
        if (!open) onClose();
      }}
    >
      <DialogContent className="max-h-5/6 overflow-auto sm:max-w-5xl">
        <DialogTitle>Comparateur de projets</DialogTitle>
        <DialogDescription>Deux projets enregistrés, panneau par panneau.</DialogDescription>
        <ProjectResultsComparison {...props} />
      </DialogContent>
    </Dialog>
  );
}
