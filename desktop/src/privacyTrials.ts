export function trialBadge(status: string) {
  if (status === 'rejected') return 'Découpe refusée';
  if (status === 'review_required') return 'Découpe à revoir';
  return 'Découpe provisoire acceptée';
}
