import type { Evidence, Observation } from '../../evidence/config/models.ts'

// One thing seen by a camera, for a stretch of time: a bar on the timeline.
export type Bar = {
  id: string
  label: string
  start: number // milliseconds
  end: number
  tone: 'person' | 'vehicle' | 'bag' | 'other'
  carried: boolean
  observation: Observation
}
// One video, with everything seen in it.
export type Lane = { evidence: Evidence; bars: Bar[] }
// A picture with a time: one point, not a stretch.
export type Moment = { evidence: Evidence; at: number; until?: number; note?: string }
// Evidence that cannot be placed on the timeline, and the plain reason why.
export type Left = { evidence: Evidence; reason: string }

export type Timeline = {
  lanes: Lane[]
  moments: Moment[]
  left: Left[]
  from: number
  to: number
  incidentInView: boolean // false when the incident is far from the evidence, so it is left off the axis
}

const VEHICLES = new Set(['car', 'motorcycle', 'bus', 'truck', 'bicycle'])
const BAGS = new Set(['backpack', 'handbag', 'suitcase'])

export function toneOf(objectClass: string): Bar['tone'] {
  if (objectClass === 'person') return 'person'
  if (VEHICLES.has(objectClass)) return 'vehicle'
  if (BAGS.has(objectClass)) return 'bag'
  return 'other'
}

function words(text: string): string {
  const t = text.replaceAll('_', ' ')
  return t.charAt(0).toUpperCase() + t.slice(1)
}

const known = (value: string | undefined) => (value && value !== 'unknown' && value !== 'mixed' ? value : null)

export function barLabel(o: Observation): string {
  const direction = o.attributes.direction?.value
  const colour =
    o.object_class === 'person'
      ? known(o.attributes.upper_colour?.value) && `${known(o.attributes.upper_colour?.value)} top`
      : known(o.attributes.colour?.value)
  return [words(o.object_class), colour, direction].filter(Boolean).join(' · ')
}

export function buildTimeline(
  evidence: Evidence[],
  observations: Observation[],
  incidentStart: string,
  incidentEnd: string | null,
): Timeline {
  const lanes: Lane[] = []
  const moments: Moment[] = []
  const left: Left[] = []

  for (const item of evidence.filter((e) => !e.withdrawn)) {
    if (item.status !== 'ready') {
      left.push({ evidence: item, reason: 'Still being read, or it could not be read.' })
    } else if (item.kind === 'video') {
      const bars: Bar[] = observations
        .filter((o) => o.evidence_id === item.id && o.starts_at && o.ends_at)
        .map((o) => ({
          id: o.id,
          label: barLabel(o),
          start: new Date(o.starts_at as string).getTime(),
          end: new Date(o.ends_at as string).getTime(),
          tone: toneOf(o.object_class),
          carried: o.parent_id !== null,
          observation: o,
        }))
        .sort((a, b) => a.start - b.start)
      if (bars.length) lanes.push({ evidence: item, bars })
      else if (!item.recorded_at) {
        left.push({ evidence: item, reason: 'No recording time was given. It is searchable, but left out of the timeline.' })
      } else left.push({ evidence: item, reason: 'Nothing was found in this video.' })
    } else if (item.kind === 'image') {
      if (item.recorded_at) moments.push({ evidence: item, at: new Date(item.recorded_at).getTime() })
      else left.push({ evidence: item, reason: 'No time was given for this picture.' })
    } else {
      const times = item.facts?.times ?? []
      if (times.length) {
        for (const t of times) {
          const at = new Date(t.from).getTime()
          const until = new Date(t.to).getTime()
          const note = [t.approximate && 'about', t.assumed_date && 'date assumed', t.assumed_half_day && 'AM/PM assumed']
            .filter(Boolean).join(', ')
          moments.push({ evidence: item, at, until: until > at ? until : undefined, note: `"${t.text}"${note ? ` (${note})` : ''}` })
        }
      } else if (item.facts?.times === undefined) {
        left.push({ evidence: item, reason: 'Read before times were supported. Press Read again on the Evidence tab.' })
      } else left.push({ evidence: item, reason: 'No time was found in this statement.' })
    }
  }

  const evidenceTimes = [
    ...lanes.flatMap((l) => l.bars.flatMap((b) => [b.start, b.end])),
    ...moments.flatMap((m) => (m.until ? [m.at, m.until] : [m.at])),
  ]
  const incidentTimes = [new Date(incidentStart).getTime(), ...(incidentEnd ? [new Date(incidentEnd).getTime()] : [])]
  // Zoom to where the evidence is. The incident joins the axis only when it is within two hours of it;
  // otherwise every clip would shrink to a sliver.
  const TWO_HOURS = 2 * 60 * 60 * 1000
  const near =
    evidenceTimes.length === 0 ||
    (Math.min(...incidentTimes) >= Math.min(...evidenceTimes) - TWO_HOURS &&
      Math.max(...incidentTimes) <= Math.max(...evidenceTimes) + TWO_HOURS)
  const times = near ? [...evidenceTimes, ...incidentTimes] : evidenceTimes
  let from = Math.min(...times)
  let to = Math.max(...times)
  if (to - from < 60_000) to = from + 60_000
  const pad = (to - from) * 0.03
  from -= pad
  to += pad
  return { lanes, moments, left, from, to, incidentInView: near }
}

// Where a moment sits on the axis, as a percentage from the left.
export const percent = (t: number, from: number, to: number) => ((t - from) / (to - from)) * 100

const ZONE = 'Asia/Kolkata'
export const timeText = (ms: number) =>
  new Intl.DateTimeFormat('en-IN', { timeZone: ZONE, timeStyle: 'medium' }).format(new Date(ms))
export const dateText = (ms: number) =>
  new Intl.DateTimeFormat('en-IN', { timeZone: ZONE, dateStyle: 'medium' }).format(new Date(ms))
