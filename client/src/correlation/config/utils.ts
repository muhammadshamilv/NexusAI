import type { Link, Strength } from './models.ts'

export const linkKeys = {
  list: (caseId: string) => ['cases', caseId, 'links'] as const,
  // Under the list key, so anything that refreshes the links refreshes the scenes too.
  scenes: (caseId: string) => ['cases', caseId, 'links', 'scenes'] as const,
}

export const STRENGTH_WORD: Record<Strength, string> = { strong: 'Strong', moderate: 'Moderate', weak: 'Weak' }

const zone = 'Asia/Kolkata'

export function timeRange(start: string | null, end: string | null): string | null {
  if (!start) return null
  const f = new Intl.DateTimeFormat('en-IN', { timeZone: zone, timeStyle: 'medium' })
  const a = f.format(new Date(start))
  return end && end !== start ? `${a} to ${f.format(new Date(end))}` : a
}

// What people see in the list: rejected links are hidden unless asked for.
export const isRejected = (link: Link) => link.decision === 'irrelevant'

export const STRENGTH_STYLE: Record<Strength, string> = {
  strong: 'bg-emerald-950 text-emerald-300 ring-emerald-400/30',
  moderate: 'bg-amber-950 text-amber-300 ring-amber-400/30',
  weak: 'bg-raised text-body ring-slate-400/30',
}
