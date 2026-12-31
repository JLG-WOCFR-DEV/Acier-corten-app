type Finding = { code: string; message: string; severity: string; position_mm?: unknown; cluster_bounds_mm?: unknown };
const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);
/** A selection belongs to one panel of one revision. */
export function findingContext(path: string | undefined, revision: string | null | undefined, panel: number) {
  return JSON.stringify([path, revision, panel]);
}
export function cuttingReviewSelection(
  data: {
    path: string;
    project: { active_revision: string | null };
    panels: readonly { index: number; findings: Finding[] }[];
  },
  panel: number,
  // The review's finding as the worker sent it, extent included.
  finding: Readonly<Record<string, unknown>> | null,
) {
  const target = data.panels.find((item) => item.index === panel);
  const stored =
    finding &&
    target?.findings.find(
      (item) =>
        item.code === finding.code &&
        item.message === finding.message &&
        item.severity === finding.severity &&
        same(item.position_mm, finding.position_mm) &&
        // A grouped finding is examined as one zone: its extent belongs to its identity.
        same(item.cluster_bounds_mm, finding.cluster_bounds_mm),
    );
  return stored ? { context: findingContext(data.path, data.project.active_revision, panel), value: stored } : null;
}
