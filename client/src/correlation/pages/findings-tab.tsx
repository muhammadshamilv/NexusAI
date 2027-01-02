import { Printer } from 'lucide-react'
import { formatDateTime } from '../../cases/config/utils.ts'
import { useKeptResults } from '../../search/config/hooks.ts'
import type { KeptResult } from '../../search/config/models.ts'
import { useLinks } from '../config/hooks.ts'
import type { Link } from '../config/models.ts'
import { STRENGTH_STYLE, STRENGTH_WORD, timeRange } from '../config/utils.ts'
import { ReasonLine } from './reason-line.tsx'

function Finding({ link, number }: { link: Link; number: number }) {
  const { a, b } = link.labels
  const when = timeRange(b.starts_at, b.ends_at)
  return (
    <article className="break-inside-avoid rounded-xl border border-emerald-500/60 bg-panel p-4">
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <span className="font-mono text-sm text-muted">{number}</span>
        <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${STRENGTH_STYLE[link.strength]}`}>
          {STRENGTH_WORD[link.strength]}
        </span>
      </div>
      <div className="grid gap-3 text-sm sm:grid-cols-2">
        <div className="rounded-md bg-page p-3">
          <p className="text-xs uppercase tracking-wide text-muted">Said · {a.title}</p>
          <p className="mt-1 text-ink">&ldquo;{a.text}&rdquo;</p>
        </div>
        <div className="rounded-md bg-page p-3">
          <p className="text-xs uppercase tracking-wide text-muted">
            {b.kind === 'image' ? 'Picture' : 'Video'} · {b.title}
          </p>
          <p className="mt-1 text-ink">{b.summary}</p>
          {when && <p className="text-muted">{when}</p>}
        </div>
      </div>
      <p className="mb-1.5 mt-4 text-xs font-medium uppercase tracking-wide text-muted">Why</p>
      <ul className="space-y-1.5">
        {link.reasons.map((reason) => (
          <ReasonLine key={`${reason.code}-${reason.text}`} reason={reason} />
        ))}
      </ul>
      {link.note && <p className="mt-3 text-sm text-body">Note: {link.note}</p>}
      {link.decided_by && link.decided_at && (
        <p className="mt-3 text-xs text-muted">
          Accepted by {link.decided_by}, {formatDateTime(link.decided_at)}
        </p>
      )}
    </article>
  )
}

function FoundBySearch({ r, number }: { r: KeptResult; number: number }) {
  const when = timeRange(r.starts_at, r.ends_at)
  return (
    <article className="break-inside-avoid rounded-xl border border-emerald-500/60 bg-panel p-4">
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <span className="font-mono text-sm text-muted">{number}</span>
        <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${STRENGTH_STYLE[r.strength]}`}>
          {STRENGTH_WORD[r.strength]}
        </span>
        <span className="text-xs text-muted">Found by search</span>
      </div>
      <div className="grid gap-3 text-sm sm:grid-cols-2">
        <div className="rounded-md bg-page p-3">
          <p className="text-xs uppercase tracking-wide text-muted">Searched for</p>
          <p className="mt-1 text-ink">&ldquo;{r.query}&rdquo;</p>
        </div>
        <div className="rounded-md bg-page p-3">
          <p className="text-xs uppercase tracking-wide text-muted">
            {r.evidence.kind === 'image' ? 'Picture' : 'Video'} · {r.evidence.title}
          </p>
          <p className="mt-1 text-ink">{r.summary}</p>
          {when && <p className="text-muted">{when}</p>}
        </div>
      </div>
      {r.reasons.length > 0 && (
        <>
          <p className="mb-1.5 mt-4 text-xs font-medium uppercase tracking-wide text-muted">Why</p>
          <ul className="space-y-1.5">
            {r.reasons.map((reason) => (
              <ReasonLine key={reason.text} reason={{ ...reason, code: 'search', weight: 0, pointer: null }} />
            ))}
          </ul>
        </>
      )}
      {r.note && <p className="mt-3 text-sm text-body">Note: {r.note}</p>}
      <p className="mt-3 text-xs text-muted">
        Accepted by {r.decided_by}, {formatDateTime(r.decided_at)}
      </p>
    </article>
  )
}

// Links a person accepted, and search results a person accepted. Each one says what was said, what was seen, and why they match.
export function FindingsTab({ caseId }: { caseId: string }) {
  const links = useLinks(caseId)
  const kept = useKeptResults(caseId)
  if (links.isPending) return <p className="text-muted">Loading findings…</p>
  if (kept.isPending) return <p className="text-muted">Loading findings…</p>
  if (links.isError) return <p className="text-red-300">{links.error.message}</p>

  const accepted = links.data
    .filter((l) => l.decision === 'relevant')
    .sort((x, y) => (x.labels.b.starts_at ?? '').localeCompare(y.labels.b.starts_at ?? ''))
  const found = kept.data ?? []
  const total = accepted.length + found.length
  const waiting = links.data.filter((l) => l.decision === null).length

  return (
    <div>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-body">
          {total} confirmed finding{total === 1 ? '' : 's'}
          {waiting > 0 && <span className="text-muted"> · {waiting} links still waiting for you</span>}
        </p>
        {total > 0 && (
          <button
            type="button"
            onClick={() => window.print()}
            className="flex items-center gap-1.5 rounded-md border border-line-strong bg-panel px-3 py-2 text-sm font-medium text-body hover:bg-raised print:hidden"
          >
            <Printer className="size-4" aria-hidden /> Print
          </button>
        )}
      </div>

      {total === 0 ? (
        <div className="rounded-xl border border-dashed border-line-strong bg-panel p-10 text-center text-muted">
          Nothing confirmed yet. Accept a link or a search result on the Links tab and it appears here.
        </div>
      ) : (
        <>
          <div className="space-y-4">
            {accepted.map((link, i) => (
              <Finding key={link.id} link={link} number={i + 1} />
            ))}
            {found.map((r, i) => (
              <FoundBySearch key={r.id} r={r} number={accepted.length + i + 1} />
            ))}
          </div>
          <p className="mt-6 text-xs text-muted">
            These are leads that a person checked. They describe clothes, colours and vehicles only. They do not identify anyone.
          </p>
        </>
      )}
    </div>
  )
}
