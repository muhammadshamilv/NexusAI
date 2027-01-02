import { useQuery } from '@tanstack/react-query'
import { useRef, useState } from 'react'
import { Box } from '../../evidence/pages/evidence-viewer.tsx'
import { EvidenceService } from '../../evidence/config/services.ts'
import { boxAt, evidenceKeys, fileUrl, TONES } from '../../evidence/config/utils.ts'
import type { Observation } from '../../evidence/config/models.ts'

const LOOK = 'this one'

// Shows the exact picture or video moment a link points at, with a box around only that one.
export function SeeIt({ caseId, observationId, evidenceId }: { caseId: string; observationId: string | null; evidenceId: string }) {
  const observations = useQuery({
    queryKey: evidenceKeys.observations(caseId),
    queryFn: () => EvidenceService.observations(caseId),
  })
  if (observations.isPending) return <p className="text-sm text-muted">Opening…</p>
  const o = observations.data?.find((x) => x.id === observationId)
  if (!o) return <p className="text-sm text-muted">This one can no longer be shown, because the evidence was read again.</p>
  const src = fileUrl(caseId, evidenceId)
  return o.source === 'video' ? <VideoMoment src={src} o={o} /> : <PictureMoment src={src} o={o} />
}

function PictureMoment({ src, o }: { src: string; o: Observation }) {
  const b = o.box
  return (
    <div className="relative inline-block max-w-full">
      <img src={src} alt="The picture this link points at" className="max-h-[24rem] max-w-full rounded-lg" />
      {b && b.x1 !== undefined && (
        <Box name={LOOK} box={[b.x1, b.y1 ?? 0, b.x2 ?? 0, b.y2 ?? 0, b.width, b.height]} />
      )}
    </div>
  )
}

function VideoMoment({ src, o }: { src: string; o: Observation }) {
  const video = useRef<HTMLVideoElement>(null)
  const [now, setNow] = useState(o.box?.video_start ?? 0)
  const start = Math.max((o.box?.video_start ?? 0) - 1, 0) // start a second early so you see them arrive
  const end = (o.box?.video_end ?? 0) + 1
  const box = boxAt(o, now)
  return (
    <div>
      <div className="relative inline-block max-w-full">
        <video
          ref={video}
          src={src}
          controls
          controlsList="nofullscreen"
          onLoadedMetadata={(e) => {
            e.currentTarget.currentTime = start
            void e.currentTarget.play().catch(() => undefined)
          }}
          onTimeUpdate={(e) => {
            const t = e.currentTarget.currentTime
            setNow(t)
            if (t > end) e.currentTarget.pause() // stop after they leave, so it never runs on to other people
          }}
          className="max-h-[24rem] max-w-full rounded-lg bg-black"
        />
        {box && (
          <div className="pointer-events-none absolute inset-0">
            <Box name={LOOK} box={box} />
          </div>
        )}
      </div>
      <button
        type="button"
        onClick={() => {
          if (!video.current) return
          video.current.currentTime = start
          void video.current.play()
        }}
        className="mt-2 text-sm font-medium text-brand-400 hover:underline"
      >
        Watch this moment again
      </button>
    </div>
  )
}

export type SceneThing = { observationId: string | null; label: string }

// One picture or video with a box on EVERY matched thing at once, each with its own colour and its statement words.
export function SeeScene({ caseId, evidenceId, things }: { caseId: string; evidenceId: string; things: SceneThing[] }) {
  const observations = useQuery({
    queryKey: evidenceKeys.observations(caseId),
    queryFn: () => EvidenceService.observations(caseId),
  })
  if (observations.isPending) return <p className="text-sm text-muted">Opening…</p>
  const found = things
    .map((t, tone) => ({ o: observations.data?.find((x) => x.id === t.observationId), label: t.label, tone }))
    .filter((x): x is { o: Observation; label: string; tone: number } => !!x.o)
  if (found.length === 0) return <p className="text-sm text-muted">This scene can no longer be shown, because the evidence was read again.</p>
  const src = fileUrl(caseId, evidenceId)
  return (
    <div>
      {found[0].o.source === 'video' ? <VideoScene src={src} found={found} /> : <PictureScene src={src} found={found} />}
      <ul className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-sm text-body">
        {found.map((f) => (
          <li key={f.o.id} className="flex items-center gap-1.5">
            <span className={`size-2.5 rounded-full ${TONES[f.tone % TONES.length].dot}`} aria-hidden /> {f.label}
          </li>
        ))}
      </ul>
    </div>
  )
}

type Found = { o: Observation; label: string; tone: number }

function PictureScene({ src, found }: { src: string; found: Found[] }) {
  return (
    <div className="relative inline-block max-w-full">
      <img src={src} alt="The picture this scene points at" className="max-h-[24rem] max-w-full rounded-lg" />
      {found.map(({ o, label, tone }) =>
        o.box && o.box.x1 !== undefined ? (
          <Box key={o.id} name={label} tone={tone} box={[o.box.x1, o.box.y1 ?? 0, o.box.x2 ?? 0, o.box.y2 ?? 0, o.box.width, o.box.height]} />
        ) : null,
      )}
    </div>
  )
}

function VideoScene({ src, found }: { src: string; found: Found[] }) {
  const video = useRef<HTMLVideoElement>(null)
  const first = Math.min(...found.map((f) => f.o.box?.video_start ?? 0))
  const last = Math.max(...found.map((f) => f.o.box?.video_end ?? 0))
  const [now, setNow] = useState(first)
  const start = Math.max(first - 1, 0)
  const end = last + 1
  return (
    <div>
      <div className="relative inline-block max-w-full">
        <video
          ref={video}
          src={src}
          controls
          controlsList="nofullscreen"
          onLoadedMetadata={(e) => {
            e.currentTarget.currentTime = start
            void e.currentTarget.play().catch(() => undefined)
          }}
          onTimeUpdate={(e) => {
            const t = e.currentTarget.currentTime
            setNow(t)
            if (t > end) e.currentTarget.pause() // stop after the scene, so it never runs on to other people
          }}
          className="max-h-[24rem] max-w-full rounded-lg bg-black"
        />
        <div className="pointer-events-none absolute inset-0">
          {found.map(({ o, label, tone }) => {
            const box = boxAt(o, now)
            return box ? <Box key={o.id} name={label} tone={tone} box={box} /> : null
          })}
        </div>
      </div>
      <button
        type="button"
        onClick={() => {
          if (!video.current) return
          video.current.currentTime = start
          void video.current.play()
        }}
        className="ml-3 text-sm font-medium text-brand-400 hover:underline"
      >
        Watch this scene again
      </button>
    </div>
  )
}
