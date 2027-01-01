import type { ReactNode } from 'react'
import { formatDateTime } from '../../cases/config/utils.ts'
import { STRENGTH_STYLE } from '../../correlation/config/utils.ts'
import { KIND_LABEL, STATUS_LABEL } from '../../evidence/config/utils.ts'
import { useDashboard } from '../config/hooks.ts'

type Go = (tab: 'Evidence' | 'Links', filter?: 'waiting' | 'accepted') => void

function Card({ label, value, note, onClick }: { label: string; value: number; note: string; onClick?: () => void }) {
  const inside = (
    <>
      <p className="text-xs uppercase tracking-wide text-muted">{label}</p>
      <p className="mt-1 text-3xl font-semibold text-ink">{value}</p>
      <p className="mt-1 text-xs text-muted">{note}</p>
    </>
  )
  if (!onClick) return <div className="rounded-xl border border-line bg-panel p-4">{inside}</div> // only a number: nothing to open
  return (
    <button type="button" onClick={onClick} className="rounded-xl border border-line bg-panel p-4 text-left hover:bg-raised">
      {inside}
    </button>
  )
}

function Chip({ text }: { text: string }) {
  return <span className="rounded-full border border-line px-3 py-1 text-sm text-body">{text}</span>
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="rounded-xl border border-line bg-panel p-4">
      <h3 className="mb-2 text-sm font-medium text-ink">{title}</h3>
      {children}
    </section>
  )
}

export function Dashboard({ caseId, go }: { caseId: string; go: Go }) {
  const query = useDashboard(caseId)
  if (query.isPending) return <p className="mb-6 text-muted">Loading the numbers…</p>
  if (query.isError) return <p className="mb-6 text-red-300">{query.error.message}</p>
  const d = query.data

  return (
    <div className="mb-8 space-y-4">
      {d.problems.length > 0 && (
        <div className="rounded-xl border border-red-400/40 bg-red-950/40 p-4">
          <h3 className="text-sm font-medium text-red-200">
            {d.problems.length} item{d.problems.length === 1 ? '' : 's'} could not be read
          </h3>
          <ul className="mt-1 space-y-1 text-sm text-red-200">
            {d.problems.map((p) => (
              <li key={p.evidence_id}>
                <strong>{p.title}</strong>
                {p.message ? `: ${p.message}` : ''}
              </li>
            ))}
          </ul>
          <button type="button" onClick={() => go('Evidence')} className="mt-2 text-sm font-medium text-red-100 underline">
            Open the Evidence tab to try again
          </button>
        </div>
      )}

      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Card label="Evidence" value={d.evidence.total} note="not withdrawn" onClick={() => go('Evidence')} />
        <Card label="Waiting for you" value={d.links.waiting} note="links to accept or reject" onClick={() => go('Links', 'waiting')} />
        <Card label="Accepted links" value={d.links.accepted} note={`${d.links.possible} possible in all`} onClick={() => go('Links', 'accepted')} />
        <Card label="People seen" value={d.seen.people} note="in videos and pictures" />
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <Section title="Evidence">
          {d.evidence.total === 0 ? (
            <p className="text-sm text-muted">Nothing uploaded yet.</p>
          ) : (
            <>
              <div className="flex flex-wrap gap-2">
                {d.evidence.by_kind.map((k) => (
                  <Chip key={k.kind} text={`${k.count} ${KIND_LABEL[k.kind] ?? k.kind}`} />
                ))}
              </div>
              <div className="mt-2 flex flex-wrap gap-2">
                {d.evidence.by_status.map((s) => (
                  <Chip key={s.status} text={`${s.count} ${STATUS_LABEL[s.status] ?? s.status}`} />
                ))}
              </div>
            </>
          )}
        </Section>

        <Section title="What the cameras and pictures show">
          <div className="flex flex-wrap gap-2">
            <Chip text={`${d.seen.people} people`} />
            <Chip text={`${d.seen.vehicles} vehicles`} />
            <Chip text={`${d.seen.bags} bags`} />
          </div>
          <p className="mt-2 text-sm text-muted">
            {d.seen.timeline_tracks === 0
              ? 'Nothing from a video is on the timeline yet.'
              : `${d.seen.timeline_tracks} video track${d.seen.timeline_tracks === 1 ? '' : 's'} on the timeline, from ${formatDateTime(d.seen.first_seen as string)} to ${formatDateTime(d.seen.last_seen as string)}.`}
          </p>
        </Section>
      </div>

      <Section title="Strongest links (suggestions, not facts)">
        {d.links.strongest.length === 0 ? (
          <p className="text-sm text-muted">No links yet. Upload a statement and a video, or a picture, and they are found by themselves.</p>
        ) : (
          <ul className="space-y-2">
            {d.links.strongest.map((l) => (
              <li key={l.id} className="flex flex-wrap items-center gap-2 text-sm">
                <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium capitalize ring-1 ring-inset ${STRENGTH_STYLE[l.strength]}`}>{l.strength}</span>
                <span className="text-ink">&ldquo;{l.said}&rdquo;</span>
                <span className="text-muted">→</span>
                <span className="text-body">
                  {l.seen} <span className="text-muted">({l.seen_title})</span>
                </span>
                {l.decision === 'relevant' && <span className="text-emerald-300">Accepted</span>}
              </li>
            ))}
          </ul>
        )}
        {d.links.possible > 0 && (
          <button type="button" onClick={() => go('Links')} className="mt-3 text-sm font-medium text-brand-400 hover:underline">
            See all {d.links.possible} possible link{d.links.possible === 1 ? '' : 's'}
          </button>
        )}
      </Section>
    </div>
  )
}
