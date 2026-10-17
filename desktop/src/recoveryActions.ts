export type RecoveryAction = 'recover_project' | 'resume_pending_project';

export function recoveryActions(message: string): RecoveryAction[] {
  const actions: RecoveryAction[] = [];
  if (message.includes('recover_project')) actions.push('recover_project');
  if (message.includes('resume_pending_project')) actions.push('resume_pending_project');
  return actions;
}
