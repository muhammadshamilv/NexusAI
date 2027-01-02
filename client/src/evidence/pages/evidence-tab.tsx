import { Ban, Pencil, FileText, Image, RotateCw, Video } from 'lucide-react'
import { useState } from 'react'
import { useCameras, useEditEvidence, useObservations, useEvidenceList, useRetryEvidence, useWithdrawEvidence } from '../config/hooks.ts'
import type { Evidence, EvidenceChanges } from '../config/models.ts'
import { KIND_LABEL, STATUS_LABEL, isBusy, sizeText } from '../config/utils.ts'
import { formatDateTime } from '../../cases/config/utils.ts'

const ZONE = 'Asia/Kolkata'

/** The value a date box needs, in the same clock the site shows (India time). */
function toLocalInput(iso: string | null): string {
  if (!iso) return ''
  const parts = new Intl.DateTimeFormat('sv-SE', {
    timeZone: ZONE, hour12: false, year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit', second: '2-digit',
  }).format(new Date(iso))
  return parts.replace(' ', 'T')
}

const toInstant = (local: string) => `${local.length === 16 ? `${local}:00` : local}+05:30`
import { EvidenceViewer } from './evidence-viewer.tsx'
import { UploadPanel } from './upload-panel.tsx'

const ICON = { statement: FileText, image: Image, video: Video } as const
const BADGE: Record<string, string> = {
  queued: 'bg-raised text-body',
  processing: 'bg-amber-950 text-amber-300',
  ready: 'bg-emerald-950 text-emerald-300',
  failed: 'bg-red-950 text-red-200',
}

function Row({ item, caseId, canUpload, canWithdraw, closed, open, onOpen }: {
  item: Evidence
  caseId: string
  canUpload: boolean
  canWithdraw: boolean
  closed: boolean
  open: boolean
  onOpen: () => void
}) {
  const retry = useRetryEvidence(caseId)
  const withdraw = useWithdrawEvidence(caseId)
  const edit = useEditEvidence(caseId)
  const cameras = useCameras(caseId)
  const [draft, setDraft] = useState<{ title: string; label: string; when: string; camera: string } | null>(null)
  const hasTime = item.kind === 'video' || item.kind === 'image'
  const Icon = ICON[item.kind as keyof typeof ICON] ?? FileText
  const [reason, setReason] = useState<string | null>(null)

  return (
    <li className={`px-4 py-3 ${open ? 'bg-raised shadow-[inset_3px_0_0_0_var(--color-brand-400)]' : ''}`}>
      <div className="flex items-start gap-3">
        <Icon className="mt-0.5 size-5 shrink-0 text-muted" aria-hidden />
        <button type="button" onClick={onOpen} className="min-w-0 flex-1 text-left">
          <span className="block truncate text-sm font-medium text-ink">{item.title}</span>
          <span className="block text-xs text-muted">
            {KIND_LABEL[item.kind] ?? item.kind}
            {item.witness_label && ` · ${item.witness_label}`} · {sizeText(item.size_bytes)}
          </span>
          <span className="block text-xs text-muted">added {formatDateTime(item.created_at)}</span>
          {hasTime && <span className="block text-xs text-muted">recorded {item.recorded_at ? formatDateTime(item.recorded_at) : 'time not set'}</span>}
        </button>
        <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${BADGE[item.status]}`}>{STATUS_LABEL[item.status]}</span>
      </div>
      <div className="mt-2 flex flex-wrap gap-2 pl-8 empty:hidden">
        {(item.status === 'failed' || item.status === 'ready') && canUpload && !closed && (
          <button type="button" onClick={() => retry.mutate(item.id)} disabled={retry.isPending} className="flex items-center gap-1 rounded-md border border-line-strong px-2 py-1 text-xs font-medium hover:bg-raised">
            <RotateCw className="size-3.5" aria-hidden /> {item.status === 'failed' ? 'Try again' : 'Read again'}
          </button>
        )}
        {canUpload && !closed && draft === null && (
          <button type="button" onClick={() => setDraft({ title: item.title, label: item.witness_label, when: toLocalInput(item.recorded_at), camera: item.camera_id ?? '' })} className="flex items-center gap-1 rounded-md border border-line-strong px-2 py-1 text-xs font-medium hover:bg-raised">
            <Pencil className="size-3.5" aria-hidden /> Edit
          </button>
        )}
        {canWithdraw && !closed && reason === null && (
          <button type="button" onClick={() => setReason('')} className="flex items-center gap-1 rounded-md border border-line-strong px-2 py-1 text-xs font-medium text-body hover:bg-raised">
            <Ban className="size-3.5" aria-hidden /> Withdraw
          </button>
        )}
      </div>
      {item.status === 'failed' && item.status_message && <p className="mt-1 pl-8 text-xs text-red-300">{item.status_message}</p>}
      {item.status === 'ready' && item.status_message && <p className="mt-1 pl-8 text-xs text-muted">{item.status_message}</p>}
      {draft !== null && (
        <form
          className="mt-2 grid gap-2 pl-8 text-sm"
          onSubmit={(e) => {
            e.preventDefault()
            const changes: EvidenceChanges = {}
            if (draft.title.trim() !== item.title) changes.title = draft.title.trim()
            if (item.kind === 'statement' && draft.label.trim() !== item.witness_label) changes.witness_label = draft.label.trim()
            if (hasTime) {
              if (draft.when && draft.when !== toLocalInput(item.recorded_at)) changes.recorded_at = toInstant(draft.when)
              if (draft.camera !== (item.camera_id ?? '')) changes.camera_id = draft.camera || null
            }
            if (Object.keys(changes).length) edit.mutate({ id: item.id, changes })
            setDraft(null)
          }}
        >
          <label className="grid gap-1 text-xs text-muted">Name
            <input aria-label="Name" autoFocus value={draft.title} onChange={(e) => setDraft({ ...draft, title: e.target.value })} maxLength={150} className="rounded-md border border-line-strong px-3 py-1.5 text-sm text-ink" />
          </label>
          {item.kind === 'statement' && (
            <label className="grid gap-1 text-xs text-muted">Witness label
              <input aria-label="Witness label" value={draft.label} onChange={(e) => setDraft({ ...draft, label: e.target.value })} maxLength={60} className="rounded-md border border-line-strong px-3 py-1.5 text-sm text-ink" />
            </label>
          )}
          {hasTime && (
            <>
              <label className="grid gap-1 text-xs text-muted">Camera
                <select aria-label="Camera" value={draft.camera} onChange={(e) => setDraft({ ...draft, camera: e.target.value })} className="rounded-md border border-line-strong px-3 py-1.5 text-sm text-ink">
                  {item.kind === 'image' && <option value="">No camera</option>}
                  {cameras.data?.map((c) => <option key={c.id} value={c.id}>{c.name}{c.place ? ` · ${c.place}` : ''}</option>)}
                </select>
              </label>
              <label className="grid gap-1 text-xs text-muted">When it was recorded
                <input aria-label="When it was recorded" type="datetime-local" step="1" value={draft.when} onChange={(e) => setDraft({ ...draft, when: e.target.value })} className="rounded-md border border-line-strong px-3 py-1.5 text-sm text-ink" />
              </label>
              <p className="text-xs text-muted">A new camera or time makes the computer read it again.</p>
            </>
          )}
          <div className="flex gap-2">
            <button type="submit" disabled={!draft.title.trim() || edit.isPending} className="rounded-md bg-brand-600 px-3 py-1.5 text-sm font-medium text-white disabled:opacity-50">Save</button>
            <button type="button" onClick={() => setDraft(null)} className="rounded-md px-3 py-1.5 text-sm text-body">Cancel</button>
          </div>
        </form>
      )}
      {edit.error && <p className="mt-1 pl-8 text-xs text-red-300">{edit.error.message}</p>}
      {reason !== null && (
        <form
          className="mt-2 flex flex-wrap gap-2 pl-8"
          onSubmit={(e) => {
            e.preventDefault()
            if (reason.trim()) withdraw.mutate({ id: item.id, reason: reason.trim() }, { onSuccess: () => setReason(null) })
          }}
        >
          <input aria-label="Reason for withdrawing" autoFocus value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Why is it withdrawn? (kept on record, never deleted)" maxLength={300} className="min-w-0 flex-1 rounded-md border border-line-strong px-3 py-1.5 text-sm" />
          <button type="submit" className="rounded-md bg-brand-600 px-3 py-1.5 text-sm font-medium text-white">Withdraw</button>
          <button type="button" onClick={() => setReason(null)} className="rounded-md px-3 py-1.5 text-sm text-body">Cancel</button>
        </form>
      )}
      {withdraw.error && <p className="mt-1 pl-8 text-xs text-red-300">{withdraw.error.message}</p>}
    </li>
  )
}

export function EvidenceTab({ caseId, canUpload, canWithdraw, closed }: {
  caseId: string
  canUpload: boolean
  canWithdraw: boolean
  closed: boolean
}) {
  const list = useEvidenceList(caseId)
  const busy = isBusy(list.data)
  const observations = useObservations(caseId, busy)
  const [openId, setOpenId] = useState<string | null>(null)
  const items = list.data?.filter((e) => !e.withdrawn) ?? []

  return (
    <div className="grid gap-5 lg:grid-cols-[19rem_1fr_21rem]">
      <div className="overflow-hidden rounded-xl border border-line bg-panel self-start">
        <p className="border-b border-line px-4 py-3 text-xs font-medium tracking-wide text-muted">EVIDENCE · {items.length}</p>
        {list.isPending && <p className="p-6 text-sm text-muted">Loading evidence…</p>}
        {list.isError && <p className="p-6 text-sm text-red-300">{list.error.message}</p>}
        {list.data && items.length === 0 && (
          <p className="p-6 text-center text-sm text-muted">No evidence yet. Add a statement, a picture or a video.</p>
        )}
        <ul className="divide-y divide-line">
          {items.map((item) => (
            <Row key={item.id} item={item} caseId={caseId} canUpload={canUpload} canWithdraw={canWithdraw} closed={closed}
              open={openId === item.id} onOpen={() => setOpenId(openId === item.id ? null : item.id)} />
          ))}
        </ul>
      </div>
      <div className="min-w-0 self-start rounded-xl border border-line bg-panel p-5">
        {openId ? (
          <EvidenceViewer caseId={caseId} evidenceId={openId} observations={observations.data ?? []} />
        ) : (
          <p className="py-16 text-center text-sm text-muted">Pick a piece of evidence on the left to look at it here.</p>
        )}
      </div>
      <div className="self-start">
        {canUpload && !closed ? (
          <UploadPanel caseId={caseId} />
        ) : (
          <p className="rounded-xl border border-line bg-panel p-5 text-sm text-body">
            {closed ? 'This case is closed. Reopen it to add evidence.' : 'You can look at evidence but not add it.'}
          </p>
        )}
      </div>
    </div>
  )
}
