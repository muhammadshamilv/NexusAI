import { useEffect, useRef, useState } from 'react'
import { fileUrl } from '../../evidence/config/utils.ts'
import type { Observation } from '../../evidence/config/models.ts'
import type { Part } from '../config/models.ts'
import { bestShot, regionFor } from '../config/utils.ts'

const SHOW_WIDTH = 320

// Draws one person, vehicle or bag, cut out of the video or picture, and outlines the part the
// colour reader looked at. The picture never leaves this page: it is drawn on the screen only.
export function Crop({ caseId, o, part }: { caseId: string; o: Observation; part?: Part }) {
  const canvas = useRef<HTMLCanvasElement>(null)
  const [problem, setProblem] = useState<string | null>(null)
  const shot = bestShot(o)

  useEffect(() => {
    if (!shot) return
    const [x1, y1, x2, y2] = shot.box
    const pad = 0.12 // a little around the box, so you can see whose body the box covers
    const bw = x2 - x1
    const bh = y2 - y1
    const sx = Math.max(0, x1 - bw * pad)
    const sy = Math.max(0, y1 - bh * pad)
    const sw = Math.min(shot.width - sx, bw * (1 + 2 * pad))
    const sh = Math.min(shot.height - sy, bh * (1 + 2 * pad))
    const scale = Math.min(SHOW_WIDTH / sw, 420 / sh)

    function paint(source: CanvasImageSource, factor: number) {
      const c = canvas.current
      const ctx = c?.getContext('2d')
      if (!c || !ctx) return
      c.width = Math.round(sw * scale)
      c.height = Math.round(sh * scale)
      ctx.drawImage(source, sx * factor, sy * factor, sw * factor, sh * factor, 0, 0, c.width, c.height)
      if (!part) return // describing a whole person: no outline
      const [top, bottom, left, right] = regionFor(part, o.object_class)
      ctx.setLineDash([6, 4])
      ctx.lineWidth = 2
      ctx.strokeStyle = '#34d399'
      ctx.strokeRect((x1 + left * bw - sx) * scale, (y1 + top * bh - sy) * scale, (right - left) * bw * scale, (bottom - top) * bh * scale)
    }

    const src = fileUrl(caseId, o.evidence_id)
    if (o.source === 'image') {
      const img = new Image()
      img.onload = () => paint(img, img.naturalWidth / shot.width)
      img.onerror = () => setProblem('The picture could not be opened.')
      img.src = src
      return
    }
    const video = document.createElement('video')
    video.muted = true
    video.preload = 'auto'
    video.onloadedmetadata = () => {
      video.currentTime = shot.time
    }
    video.onseeked = () => paint(video, video.videoWidth / shot.width)
    video.onerror = () => setProblem('The video could not be opened.')
    video.src = src
    return () => {
      video.onseeked = null
      video.removeAttribute('src')
      video.load()
    }
    // o.id changes for each new item. The rest follows from it.
  }, [caseId, o.id, part]) // eslint-disable-line react-hooks/exhaustive-deps

  if (!shot) return <p className="text-sm text-muted">No picture of this one is available.</p>
  if (problem) return <p className="text-sm text-muted">{problem}</p>
  return <canvas ref={canvas} className="max-w-full rounded-lg bg-black" aria-label="The person or thing being checked" />
}
