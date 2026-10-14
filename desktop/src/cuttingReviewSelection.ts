type Finding = { code: string; message: string; severity: string; position_mm?: unknown };
export function cuttingReviewSelection(
  data: {
    path: string;
    project: { active_revision: string | null };
    panels: readonly { index: number; findings: Finding[] }[];
  },
  panel: number,
  finding: Finding | null,
) {
  const target = data.panels.find((item) => item.index === panel);
  const stored =
    finding &&
    target?.findings.find(
      (item) =>
        item.code === finding.code &&
        item.message === finding.message &&
        item.severity === finding.severity &&
        JSON.stringify(item.position_mm) === JSON.stringify(finding.position_mm),
    );
  return stored ? { context: JSON.stringify([data.path, data.project.active_revision, panel]), value: stored } : null;
}
