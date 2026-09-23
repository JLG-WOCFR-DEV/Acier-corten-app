export type Command = {
  id: string
  label: string
  shortcut?: string
  enabled: boolean
  reason: string
}

export function isTypingTarget(element: EventTarget | null) {
  if (!element || typeof element !== 'object') return false
  const candidate = element as {tagName?: string; isContentEditable?: boolean}
  const tag = candidate.tagName
  return tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || candidate.isContentEditable === true
}

export function filterCommands(commands: Command[], query: string) {
  const needle = query.trim().toLocaleLowerCase('fr')
  if (!needle) return commands
  return commands.filter(command => `${command.label} ${command.id}`.toLocaleLowerCase('fr').includes(needle))
}

export function clampPanelWidth(value: number, viewport: number, role: 'parameters' | 'inspection') {
  const minimum = role === 'parameters' ? 220 : 200
  const reserved = role === 'parameters' ? 640 : 620
  const maximum = Math.max(minimum, Math.min(420, viewport - reserved))
  if (!Number.isFinite(value)) return role === 'parameters' ? 270 : 290
  return Math.min(maximum, Math.max(minimum, Math.round(value)))
}

export function readPanelWidths(raw: string | null, viewport: number) {
  try {
    const value = JSON.parse(raw ?? '')
    return {
      parameters: clampPanelWidth(value.parameters, viewport, 'parameters'),
      inspection: clampPanelWidth(value.inspection, viewport, 'inspection'),
    }
  } catch {
    return {parameters: clampPanelWidth(270, viewport, 'parameters'), inspection: clampPanelWidth(290, viewport, 'inspection')}
  }
}

export const PANEL_BREAKPOINT = 1050
