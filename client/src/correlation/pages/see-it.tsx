import { useQuery } from '@tanstack/react-query'
import { useRef, useState } from 'react'
import { Box } from '../../evidence/pages/evidence-viewer.tsx'
import { EvidenceService } from '../../evidence/config/services.ts'
import { boxAt, evidenceKeys, fileUrl } from '../../evidence/config/utils.ts'
import type { Observation } from '../../evidence/config/models.ts'
import type { Link } from '../config/models.ts'

const LOOK = 'this one'

// Shows the exact picture or video moment a link points at, with a box around only that one.
export function SeeIt({ caseId, link }: { caseId: string; link: Link }) {
  const observations = useQuery({
    queryKey: evidenceKeys.observations(caseId),
    queryFn: () => EvidenceService.observations(caseId),
  })
  if (observations.isPending) return <p className="text-sm text-muted">Opening…</p>
  const o = observations.data?.find((x) => x.id === link.observation_b_id)
  if (!o) return <p className="text-sm text-muted">This one can no longer be shown, because the evidence was read again.</p>
  const src = fileUrl(caseId, link.evidence_b_id)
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
