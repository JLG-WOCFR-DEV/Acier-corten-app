export type RecipeStep = {
  id: string;
  type: string;
  parameters?: Record<string, unknown>;
  status?: string;
  panel?: number | null;
};

export function draftFromStep(step: RecipeStep) {
  return structuredClone(step.parameters ?? {});
}

export function sameDraft(draft: Record<string, unknown>, step: RecipeStep) {
  return JSON.stringify(draft) === JSON.stringify(step.parameters ?? {});
}
