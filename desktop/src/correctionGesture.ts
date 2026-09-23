export type MillimetrePoint = {x: number; y: number}

export type PreviewQueue = {
  generation: number
  context: string
  inflight: boolean
  pending: unknown | null
}

export function gestureContext(path: string, panel: number, correction: string) {
  return `${path}\u0000${panel}\u0000${correction}`
}

export function createQueue(context: string): PreviewQueue {
  return {generation: 0, context, inflight: false, pending: null}
}

export function invalidate(queue: PreviewQueue, context = queue.context): PreviewQueue {
  return {generation: queue.generation + 1, context, inflight: false, pending: null}
}

/** At most one request in flight and one newer request waiting. A context change drops both. */
export function enqueue(queue: PreviewQueue, context: string, parameters: unknown) {
  if (context !== queue.context) {
    const next = {generation: queue.generation + 1, context, inflight: true, pending: null}
    return {queue: next, send: parameters}
  }
  if (queue.inflight) return {queue: {...queue, pending: parameters}, send: null}
  return {queue: {...queue, inflight: true, pending: null}, send: parameters}
}

export function settle(queue: PreviewQueue, generation: number) {
  if (generation !== queue.generation) return {queue, send: null as unknown, accept: false}
  if (queue.pending !== null) {
    const send = queue.pending
    return {queue: {...queue, inflight: true, pending: null}, send, accept: true}
  }
  return {queue: {...queue, inflight: false}, send: null as unknown, accept: true}
}

export function finishDrag(dropped: boolean, inside: boolean) {
  return !dropped && inside ? 'commit' as const : 'drop' as const
}

export function nudge(point: MillimetrePoint, key: string, step: number, width: number, height: number) {
  const delta = key === 'ArrowLeft' ? [-step, 0] : key === 'ArrowRight' ? [step, 0] : key === 'ArrowUp' ? [0, -step] : key === 'ArrowDown' ? [0, step] : null
  if (!delta || !(step > 0) || !(width > 0) || !(height > 0)) return null
  return {
    x: Math.min(width, Math.max(0, point.x + delta[0])),
    y: Math.min(height, Math.max(0, point.y + delta[1])),
  }
}
