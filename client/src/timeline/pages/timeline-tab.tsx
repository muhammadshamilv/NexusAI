import { useState } from 'react'
import { formatDateTime } from '../../cases/config/utils.ts'
import { useCameras, useEvidenceList, useObservations } from '../../evidence/config/hooks.ts'
import { isBusy } from '../../evidence/config/utils.ts'
import { buildTimeline, dateText, percent, timeText, type Bar } from '../config/utils.ts'
import { observedAt } from '../../evidence/config/utils.ts'

const TONE: Record<Bar['tone'], string> = {
  person: 'bg-brand-400',
  vehicle: 'bg-sky-400',
  bag: 'bg-amber-400',
  other: 'bg-slate-400',
}
const GROUPS: { tone: Bar['tone']; name: string }[] = [
  { tone: 'person', name: 'People' },
  { tone: 'bag', name: 'Bags' },
  { tone: 'vehicle', name: 'Vehicles' },
  { tone: 'other', name: 'Other' },
]
const LEGEND: [Bar['tone'], string][] = [['person', 'Person'], ['vehicle', 'Vehicle'], ['bag', 'Bag']]

function LaneView({ lane, camera, from, to }: {
  lane: ReturnType<typeof buildTimeline>['lanes'][number]
  camera: string | undefined
  from: number
  to: number
}) {
  const [open, setOpen] = useState(false)
  const place = (bar: Bar) => ({
    left: `${percent(bar.start, from, to)}%`,
    width: `${Math.max(percent(bar.end, from, to) - percent(bar.start, from, to), 0.5)}%`,
  })
  return (
    <section className="border-t border-line py-2">
      <div className="mb-1 flex items-center justify-between gap-3">
        <h3 className="text-sm font-medium text-ink">
          {lane.evidence.title}
          {camera && <span className="font-normal text-muted"> · {camera}</span>}
        </h3>
        <button type="button" onClick={() => setOpen(!open)} className="rounded-md border border-line-strong px-2 py-0.5 text-xs text-body hover:bg-raised">
          {open ? 'Show the summary' : `Show each of the ${lane.bars.length} tracks`}
        </button>
      </div>
      {open
        ? lane.bars.map((bar) => (
            <div key={bar.id} className="flex items-center" title={`${bar.label} · ${observedAt(bar.observation) ?? ''}`}>
              <div className="w-56 shrink-0 truncate pr-3 text-xs text-body">
                {bar.label}
                {bar.carried && <span className="text-muted"> (carried)</span>}
              </div>
              <div className="relative h-5 flex-1">
                <div className={`absolute top-1 h-3 rounded-sm ${TONE[bar.tone]}`} style={place(bar)} />
              </div>
            </div>
          ))
        : GROUPS.map(({ tone, name }) => {
            const bars = lane.bars.filter((b) => b.tone === tone)
            if (bars.length === 0) return null
            return (
              <div key={tone} className="flex items-center">
                <div className="w-56 shrink-0 truncate pr-3 text-xs text-body">
                  {name} <span className="text-muted">({bars.length})</span>
                </div>
                <div className="relative h-5 flex-1">
                  {bars.map((bar) => (
                    <div key={bar.id} className={`absolute top-1 h-3 rounded-sm opacity-70 ${TONE[tone]}`} style={place(bar)} title={bar.label} />
                  ))}
                </div>
              </div>
            )
          })}
    </section>
  )
}

export function TimelineTab({ caseId, incidentStart, incidentEnd }: {
  caseId: string
  incidentStart: string
  incidentEnd: string | null
}) {
  const evidence = useEvidenceList(caseId)
  const busy = isBusy(evidence.data)
  const observations = useObservations(caseId, busy)
  const cameras = useCameras(caseId)

  if (evidence.isPending || observations.isPending) return <p className="text-muted">Loading the timeline…</p>
  if (evidence.isError || observations.isError) {
    return <p className="text-red-300">The timeline could not be loaded. Try again.</p>
  }

  const t = buildTimeline(evidence.data, observations.data, incidentStart, incidentEnd)
  const cameraName = (id: string | null) => cameras.data?.find((c) => c.id === id)?.name
  const ticks = [0, 25, 50, 75, 100].map((p) => ({ p, ms: t.from + ((t.to - t.from) * p) / 100 }))
  const incident = {
    left: percent(new Date(incidentStart).getTime(), t.from, t.to),
    right: incidentEnd ? percent(new Date(incidentEnd).getTime(), t.from, t.to) : null,
  }

  return (
    <div className="max-w-6xl">
      <p className="mb-4 text-sm text-muted">
        When each thing was seen, in real clock time, zoomed to where the evidence is. Date shown: {dateText(t.from)}.
      </p>

      {t.lanes.length === 0 && t.moments.length === 0 ? (
        <div className="rounded-xl border border-line bg-panel p-8 text-center text-sm text-body">
          Nothing can be placed on the timeline yet. Add a video with the time it was recorded, a picture with the
          time it was taken, or a statement that says when it happened.
        </div>
      ) : (
        <div className="rounded-xl border border-line bg-panel p-4">
          <div className="mb-3 flex flex-wrap items-center gap-4 text-xs text-muted">
            {LEGEND.map(([tone, name]) => (
              <span key={tone} className="flex items-center gap-1.5">
                <span className={`inline-block h-2.5 w-4 rounded-sm ${TONE[tone]}`} /> {name}
              </span>
            ))}
            {t.incidentInView ? (
              <span className="flex items-center gap-1.5">
                <span className="inline-block h-2.5 w-4 rounded-sm bg-red-400/30 ring-1 ring-red-400/60" /> The incident
              </span>
            ) : (
              <span>The incident ({formatDateTime(incidentStart)}) is far from this evidence, so it is not drawn.</span>
            )}
          </div>

          <div className="relative">
            <div className="pointer-events-none absolute inset-y-0 left-56 right-0" aria-hidden hidden={!t.incidentInView}>
              <div
                className="absolute inset-y-0 bg-red-400/10 ring-1 ring-red-400/40"
                style={{ left: `${incident.left}%`, width: incident.right === null ? '2px' : `${Math.max(incident.right - incident.left, 0.3)}%` }}
              />
            </div>

            <div className="mb-1 flex">
              <div className="w-56 shrink-0" />
              <div className="relative h-5 flex-1">
                {ticks.map(({ p, ms }) => (
                  <span
                    key={p}
                    className="absolute -translate-x-1/2 whitespace-nowrap text-xs text-muted first:translate-x-0 last:-translate-x-full"
                    style={{ left: `${p}%` }}
                  >
                    {timeText(ms)}
                  </span>
                ))}
              </div>
            </div>

            {t.lanes.map((lane) => (
              <LaneView key={lane.evidence.id} lane={lane} camera={cameraName(lane.evidence.camera_id)} from={t.from} to={t.to} />
            ))}

            {t.moments.length > 0 && (
              <section className="border-t border-line py-2">
                <h3 className="mb-1 text-sm font-medium text-ink">Statements and pictures</h3>
                {t.moments.map((m, i) => {
                  const from = percent(m.at, t.from, t.to)
                  const width = m.until ? Math.max(percent(m.until, t.from, t.to) - from, 0.5) : null
                  return (
                    <div key={`${m.evidence.id}-${i}`} className="flex items-center" title={`${m.evidence.title} · ${timeText(m.at)}${m.note ? ` ${m.note}` : ''}`}>
                      <div className="w-56 shrink-0 truncate pr-3 text-xs text-body">
                        {m.evidence.title}
                        <span className="text-muted"> · {m.evidence.kind === 'statement' ? 'statement' : 'picture'}</span>
                      </div>
                      <div className="relative h-5 flex-1">
                        {width === null ? (
                          <div className="absolute top-1 size-3 -translate-x-1/2 rounded-full bg-slate-200" style={{ left: `${from}%` }} />
                        ) : (
                          <div className="absolute top-1 h-3 rounded-sm bg-slate-300/70" style={{ left: `${from}%`, width: `${width}%` }} />
                        )}
                      </div>
                    </div>
                  )
                })}
              </section>
            )}
          </div>
        </div>
      )}

      {t.left.length > 0 && (
        <div className="mt-4 rounded-xl border border-line bg-panel p-4">
          <h3 className="mb-2 text-sm font-medium text-ink">Not on the timeline</h3>
          <ul className="divide-y divide-line text-sm">
            {t.left.map((l) => (
              <li key={l.evidence.id} className="flex justify-between gap-4 py-2">
                <span className="text-body">{l.evidence.title}</span>
                <span className="text-right text-muted">{l.reason}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}
