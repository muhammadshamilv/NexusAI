import type { Evidence, Observation } from './models.ts'

export const evidenceKeys = {
  list: (caseId: string) => ['cases', caseId, 'evidence'] as const,
  cameras: (caseId: string) => ['cases', caseId, 'cameras'] as const,
  observations: (caseId: string) => ['cases', caseId, 'observations'] as const,
}

export const KIND_LABEL: Record<string, string> = {
  statement: 'Statement',
  image: 'Picture',
  video: 'Video',
  report: 'Report',
  note: 'Note',
  vehicle_info: 'Vehicle information',
}

export const STATUS_LABEL: Record<string, string> = {
  queued: 'Waiting',
  processing: 'Reading…',
  ready: 'Ready',
  failed: 'Failed',
}

export function fileUrl(caseId: string, evidenceId: string): string {
  return `/api/cases/${caseId}/evidence/${evidenceId}/file`
}

export function sizeText(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`
  if (bytes < 1024 * 1024 * 1024) return `${(bytes / 1024 / 1024).toFixed(1)} MB`
  return `${(bytes / 1024 / 1024 / 1024).toFixed(2)} GB`
}

export function clock(seconds: number): string {
  const total = Math.max(0, Math.round(seconds))
  const m = Math.floor(total / 60)
  const s = total % 60
  return `${m}:${String(s).padStart(2, '0')}`
}

// Reading is still going on while anything is waiting or being read: keep asking the server.
export const isBusy = (items: Evidence[] | undefined) =>
  items?.some((e) => !e.withdrawn && (e.status === 'queued' || e.status === 'processing')) ?? false

function words(text: string): string {
  const t = text.replaceAll('_', ' ')
  return t.charAt(0).toUpperCase() + t.slice(1)
}

// "Person: upper type hoodie, upper colour blue"
export function describe(o: Observation): string {
  // A colour the camera could not read ("unknown") is left out of pictures and videos, so night clips stay readable.
  const parts = Object.entries(o.attributes)
    .filter(([name, a]) => o.source === 'text' || !(name.endsWith('colour') && a.value === 'unknown'))
    .map(([name, a]) => `${name.replaceAll('_', ' ')} ${a.value}`)
  const label = words(o.object_class)
  return parts.length ? `${label}: ${parts.join(', ')}` : label
}

export function observedAt(o: Observation): string | null {
  if (!o.starts_at) return null
  const f = new Intl.DateTimeFormat('en-IN', { timeZone: 'Asia/Kolkata', timeStyle: 'medium' })
  const start = f.format(new Date(o.starts_at))
  return o.ends_at && o.ends_at !== o.starts_at ? `${start} to ${f.format(new Date(o.ends_at))}` : start
}

// The box of a track at the moment the video is playing: the nearest saved one.
export function boxAt(o: Observation, t: number): number[] | null {
  const b = o.box
  if (!b?.samples || b.video_start === undefined || b.video_end === undefined) return null
  if (t < b.video_start - 0.3 || t > b.video_end + 0.3) return null
  let best = b.samples[0]
  for (const s of b.samples) if (Math.abs(s[0] - t) < Math.abs(best[0] - t)) best = s
  return [best[1], best[2], best[3], best[4], b.width, b.height]
}

// One colour for each thing when several are boxed at once (a whole scene).
export const TONES = [
  { border: 'border-emerald-400', label: 'bg-emerald-700', dot: 'bg-emerald-400' },
  { border: 'border-sky-400', label: 'bg-sky-700', dot: 'bg-sky-400' },
  { border: 'border-amber-400', label: 'bg-amber-700', dot: 'bg-amber-400' },
  { border: 'border-fuchsia-400', label: 'bg-fuchsia-700', dot: 'bg-fuchsia-400' },
  { border: 'border-rose-400', label: 'bg-rose-700', dot: 'bg-rose-400' },
  { border: 'border-violet-400', label: 'bg-violet-700', dot: 'bg-violet-400' },
]
