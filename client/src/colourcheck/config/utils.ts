import type { Observation } from '../../evidence/config/models.ts'
import type { Part } from './models.ts'

export const checkKeys = {
  next: (caseId: string) => ['cases', caseId, 'colour-checks', 'next'] as const,
  summary: (caseId: string) => ['cases', caseId, 'colour-checks', 'summary'] as const,
}

// The colours a person can pick when the computer was wrong. The same list as shared/taxonomy.json,
// without "unknown", and with "mixed" for a colour that really is a mix.
export const PICKABLE = ['black', 'blue', 'brown', 'green', 'grey', 'orange', 'pink', 'purple', 'red', 'white', 'yellow', 'mixed']

// Where the colour reader looks inside a box: (top, bottom, left, right) as fractions.
// KEEP THE SAME AS REGIONS in ml/nexus_ml/inference/colours.py, or the outline would lie.
const REGIONS = {
  upper: [0.18, 0.5, 0.25, 0.75],
  lower: [0.52, 0.88, 0.25, 0.75],
  vehicle: [0.35, 0.85, 0.15, 0.85],
  bag: [0.15, 0.85, 0.15, 0.85],
} as const

export function regionFor(part: Part, objectClass: string): readonly number[] {
  if (part === 'upper_colour') return REGIONS.upper
  if (part === 'lower_colour') return REGIONS.lower
  return ['backpack', 'handbag', 'suitcase'].includes(objectClass) ? REGIONS.bag : REGIONS.vehicle
}

export const PART_WORDS: Record<Part, string> = { upper_colour: 'top', lower_colour: 'trousers', colour: 'colour' }

// The frame to show: the biggest box of a track (where the colour is easiest to judge).
export function bestShot(o: Observation): { time: number; box: [number, number, number, number]; width: number; height: number } | null {
  const b = o.box
  if (!b) return null
  if (b.samples && b.samples.length > 0) {
    const area = (s: number[]) => (s[3] - s[1]) * (s[4] - s[2])
    const s = b.samples.reduce((best, cur) => (area(cur) > area(best) ? cur : best))
    return { time: s[0], box: [s[1], s[2], s[3], s[4]], width: b.width, height: b.height }
  }
  if (b.x1 === undefined) return null
  return { time: 0, box: [b.x1, b.y1 ?? 0, b.x2 ?? 0, b.y2 ?? 0], width: b.width, height: b.height }
}

export function percentWords(t: { checked: number; right: number }): string {
  return t.checked === 0 ? 'none checked yet' : `${t.right} of ${t.checked} right`
}
