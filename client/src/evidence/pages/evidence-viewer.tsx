import { Maximize, Minimize } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useEvidenceDetail } from '../config/hooks.ts'
import type { Facts, Observation } from '../config/models.ts'
import { clock, describe, fileUrl, observedAt } from '../config/utils.ts'

// A statement with the words the AI found highlighted. A negated one says "not".
function StatementView({ text, found }: { text: string; found: Observation[] }) {
  const marks = found
    .filter((o) => o.text_start !== null && o.text_end !== null)
    .sort((a, b) => (a.text_start as number) - (b.text_start as number))
  const pieces: React.ReactNode[] = []
  let at = 0
  marks.forEach((o) => {
    const start = o.text_start as number
    const end = o.text_end as number
    if (start < at) return
    pieces.push(text.slice(at, start))
    pieces.push(
      <mark
        key={o.id}
        title={describe(o)}
        className={`rounded px-0.5 ${o.is_negated ? 'bg-amber-900 text-amber-100 line-through decoration-amber-300' : 'bg-indigo-900 text-indigo-100'}`}
      >
        {text.slice(start, end)}
      </mark>,
    )
    at = end
  })
  pieces.push(text.slice(at))
  return <p className="whitespace-pre-wrap rounded-lg bg-page p-4 text-sm leading-7">{pieces}</p>
}

const WHEN = new Intl.DateTimeFormat('en-IN', { timeZone: 'Asia/Kolkata', dateStyle: 'medium', timeStyle: 'short' })

// What the statement says about when and where, with a plain note wherever the computer had to assume.
function StatementFacts({ facts }: { facts: Facts }) {
  if (facts.times === undefined) {
    return <p className="mt-3 text-sm text-muted">Read before time and place reading existed. Press Read again to read it.</p>
  }
  const times = facts.times
  const places = facts.places ?? []
  if (times.length === 0 && places.length === 0) {
    return <p className="mt-3 text-sm text-muted">No time or place was found in this statement.</p>
  }
  return (
    <dl className="mt-3 grid grid-cols-[5rem_1fr] gap-y-1 text-sm">
      {times.length > 0 && (
        <>
          <dt className="text-muted">When</dt>
          <dd className="text-body">
            {times.map((t, i) => {
              const whole = t.from === t.to ? WHEN.format(new Date(t.from)) : `${WHEN.format(new Date(t.from))} to ${WHEN.format(new Date(t.to))}`
              const notes = [
                t.approximate && 'about',
                t.assumed_date && "date taken from the case's incident day",
                t.assumed_half_day && 'AM or PM was not said, so the closest to the incident was used',
              ].filter(Boolean)
              return (
                <span key={i} className="block">
                  {whole} <span className="text-muted">(from &ldquo;{t.text}&rdquo;{notes.length ? `, ${notes.join('; ')}` : ''})</span>
                </span>
              )
            })}
          </dd>
        </>
      )}
      {places.length > 0 && (
        <>
          <dt className="text-muted">Where</dt>
          <dd className="text-body">{places.map((p) => p.text).join(' · ')}</dd>
        </>
      )}
    </dl>
  )
}

function Box({ box, name, dashed }: { box: number[]; name: string; dashed?: boolean }) {
  const [x1, y1, x2, y2, w, h] = box
  return (
    <div
      className={`pointer-events-none absolute border-2 ${dashed ? 'border-dashed' : ''} border-emerald-400`}
      style={{ left: `${(x1 / w) * 100}%`, top: `${(y1 / h) * 100}%`, width: `${((x2 - x1) / w) * 100}%`, height: `${((y2 - y1) / h) * 100}%` }}
    >
      <span className="absolute -top-5 left-0 whitespace-nowrap rounded bg-emerald-9500 px-1 text-xs text-white">{name}</span>
    </div>
  )
}

function PictureView({ src, found }: { src: string; found: Observation[] }) {
  return (
    <div className="relative inline-block max-w-full">
      <img src={src} alt="Evidence" className="max-h-[28rem] max-w-full rounded-lg" />
      {found.map((o) =>
        o.box && o.box.x1 !== undefined ? (
          <Box key={o.id} name={o.object_class} box={[o.box.x1, o.box.y1 ?? 0, o.box.x2 ?? 0, o.box.y2 ?? 0, o.box.width, o.box.height]} />
        ) : null,
      )}
    </div>
  )
}

// The box of a track at the moment the video is playing: the nearest saved one.
function boxAt(o: Observation, t: number): number[] | null {
  const b = o.box
  if (!b?.samples || b.video_start === undefined || b.video_end === undefined) return null
  if (t < b.video_start - 0.3 || t > b.video_end + 0.3) return null
  let best = b.samples[0]
  for (const s of b.samples) if (Math.abs(s[0] - t) < Math.abs(best[0] - t)) best = s
  return [best[1], best[2], best[3], best[4], b.width, b.height]
}

function VideoView({ src, found }: { src: string; found: Observation[] }) {
  const video = useRef<HTMLVideoElement>(null)
  const stage = useRef<HTMLDivElement>(null)
  const [now, setNow] = useState(0)
  const [full, setFull] = useState(false)
  const tracks = found.filter((o) => o.source === 'video')

  // The browser's own full-screen button would show only the video, not our boxes. So we make the
  // whole stage (video + boxes) go full screen with our own button instead.
  useEffect(() => {
    const onChange = () => setFull(document.fullscreenElement === stage.current)
    document.addEventListener('fullscreenchange', onChange)
    return () => document.removeEventListener('fullscreenchange', onChange)
  }, [])

  function toggleFull() {
    if (document.fullscreenElement) void document.exitFullscreen()
    else void stage.current?.requestFullscreen()
  }

  return (
    <div>
      <div ref={stage} className={full ? 'flex h-screen w-screen items-center justify-center bg-black' : ''}>
        <div className="relative inline-block max-w-full">
          <video
            ref={video}
            src={src}
            controls
            controlsList="nofullscreen"
            onTimeUpdate={(e) => setNow(e.currentTarget.currentTime)}
            className={full ? 'h-screen max-w-[100vw] bg-black' : 'max-h-[28rem] max-w-full rounded-lg bg-black'}
          />
          <div className="pointer-events-none absolute inset-0">
            {tracks.map((o) => {
              const b = boxAt(o, now)
              return b ? <Box key={o.id} name={o.object_class} box={b} /> : null
            })}
          </div>
          <button
            type="button"
            onClick={toggleFull}
            aria-label={full ? 'Exit full screen' : 'Full screen'}
            className="absolute right-2 top-2 flex items-center gap-1 rounded-md bg-black/60 px-2 py-1 text-xs font-medium text-white hover:bg-black/80"
          >
            {full ? <Minimize className="size-4" aria-hidden /> : <Maximize className="size-4" aria-hidden />}
            {full ? 'Exit full screen' : 'Full screen'}
          </button>
        </div>
      </div>
      {tracks.length > 0 && (
        <ul className="mt-3 divide-y divide-line rounded-lg border border-line text-sm">
          {tracks.map((o) => (
            <li key={o.id}>
              <button
                type="button"
                onClick={() => {
                  if (video.current && o.box?.video_start !== undefined) {
                    video.current.currentTime = o.box.video_start
                    void video.current.play()
                  }
                }}
                className="flex w-full items-center justify-between gap-3 px-3 py-2 text-left hover:bg-raised"
              >
                <span>{describe(o)}{o.parent_id ? ' (carried)' : ''}</span>
                <span className="shrink-0 text-muted">
                  {o.box?.video_start !== undefined && `${clock(o.box.video_start)} to ${clock(o.box.video_end ?? 0)}`}
                  {observedAt(o) && ` · ${observedAt(o)}`}
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

export function EvidenceViewer({ caseId, evidenceId, observations }: { caseId: string; evidenceId: string; observations: Observation[] }) {
  const detail = useEvidenceDetail(caseId, evidenceId)
  if (detail.isPending) return <p className="text-sm text-muted">Opening…</p>
  if (detail.isError) return <p className="text-sm text-red-300">{detail.error.message}</p>
  const item = detail.data
  const found = observations.filter((o) => o.evidence_id === evidenceId)
  return (
    <div>
      <p className="mb-3 text-sm font-medium text-body">{item.title}</p>
      {item.kind === 'statement' && item.has_file && (
        <div className="mb-4 grid gap-4 md:grid-cols-2">
          <div>
            <p className="mb-1 text-xs text-muted">The paper (the original, never changed)</p>
            <img src={fileUrl(caseId, evidenceId)} alt="Photo or scan of the paper statement" className="max-h-[28rem] max-w-full rounded-lg" />
          </div>
          <div>
            <p className="mb-1 text-xs text-muted">The words the computer read. Check them against the paper.</p>
            {item.text
              ? <StatementView text={item.text} found={found} />
              : <p className="rounded-lg bg-page p-4 text-sm text-muted">
                  {item.status === 'failed' ? 'No words could be read.' : 'The words are being read from the picture…'}
                </p>}
          </div>
        </div>
      )}
      {item.kind === 'statement' && !item.has_file && <StatementView text={item.text} found={found} />}
      {item.kind === 'statement' && item.status === 'ready' && <StatementFacts facts={item.facts ?? {}} />}
      {item.kind === 'image' && <PictureView src={fileUrl(caseId, evidenceId)} found={found} />}
      {item.kind === 'video' && (item.playable
        ? <VideoView src={fileUrl(caseId, evidenceId)} found={found} />
        : <p className="text-sm text-muted">The video is not ready to play yet.</p>)}
      {item.kind !== 'video' && (
        <ul className="mt-3 space-y-1 text-sm">
          {found.map((o) => (
            <li key={o.id} className={o.is_negated ? 'text-amber-300' : 'text-body'}>
              {o.is_negated ? 'Not: ' : ''}{describe(o)}{o.is_uncertain ? ' (not sure)' : ''}
            </li>
          ))}
          {found.length === 0 && item.status === 'ready' && <li className="text-muted">Nothing the system tracks was found.</li>}
        </ul>
      )}
    </div>
  )
}
