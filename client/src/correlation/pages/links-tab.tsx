import { CircleAlert, Eye, RefreshCw } from 'lucide-react'
import { useState } from 'react'
import { SearchPanel } from '../../search/pages/search-tab.tsx'
import { ReasonLine } from './reason-line.tsx'
import { SeeIt } from './see-it.tsx'
import { formatDateTime } from '../../cases/config/utils.ts'
import { useLinks, useRefreshLinks, useReviewLink } from '../config/hooks.ts'
import type { Link, Strength } from '../config/models.ts'
import { isRejected, STRENGTH_STYLE, STRENGTH_WORD, timeRange } from '../config/utils.ts'

function LinkCard({ caseId, link, canReview, pending, onDecide }: {
  caseId: string
  link: Link
  canReview: boolean
  pending: boolean
  onDecide: (decision: 'relevant' | 'irrelevant') => void
}) {
  const { b } = link.labels
  const accepted = link.decision === 'relevant'
  const rejected = isRejected(link)
  // A suggestion is drawn with a dashed line. Only a link a person accepted gets a solid one.
  const frame = accepted
    ? 'border-emerald-500/60 bg-panel'
    : rejected
      ? 'border-dashed border-line bg-panel opacity-60'
      : 'border-dashed border-line-strong bg-panel'
  const when = timeRange(b.starts_at, b.ends_at)
  const [seeing, setSeeing] = useState(false)

  return (
    <article className={`rounded-xl border p-4 ${frame}`} aria-label={`${STRENGTH_WORD[link.strength]} link`}>
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${STRENGTH_STYLE[link.strength]}`}>
          {STRENGTH_WORD[link.strength]}
        </span>
        <span className="text-xs text-muted">
          {accepted ? 'Accepted' : rejected ? 'Rejected' : 'Suggestion only, not confirmed'}
        </span>
        {link.needs_review && (
          <span className="flex items-center gap-1 rounded-full bg-amber-950 px-2 py-0.5 text-xs text-amber-300">
            <CircleAlert className="size-3" aria-hidden /> Needs review: the evidence was read again
          </span>
        )}
      </div>

      <div>
        <div className="rounded-md bg-page p-3 text-sm">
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

      {seeing && (
        <div className="mt-4 rounded-md bg-page p-3">
          <SeeIt caseId={caseId} observationId={link.observation_b_id} evidenceId={link.evidence_b_id} />
        </div>
      )}

      <div className="mt-4 flex flex-wrap items-center gap-2">
        <button
          type="button"
          onClick={() => setSeeing(!seeing)}
          className="flex items-center gap-1.5 rounded-md border border-brand-400/50 px-3 py-1.5 text-sm font-medium text-brand-300 hover:bg-raised"
        >
          <Eye className="size-4" aria-hidden /> {seeing ? 'Hide' : 'See it'}
        </button>
        {canReview && (
          <>
            <button
              type="button"
              disabled={pending || accepted}
              onClick={() => onDecide('relevant')}
              className="rounded-md bg-emerald-700 px-3 py-1.5 text-sm font-medium text-white hover:bg-emerald-600 disabled:opacity-50"
            >
              Accept
            </button>
            <button
              type="button"
              disabled={pending || rejected}
              onClick={() => onDecide('irrelevant')}
              className="rounded-md border border-line-strong px-3 py-1.5 text-sm font-medium text-body hover:bg-raised disabled:opacity-50"
            >
              Reject
            </button>
          </>
        )}
        {link.decided_by && link.decided_at && (
          <span className="text-xs text-muted">
            {link.decision === 'relevant' ? 'Accepted' : 'Rejected'} by {link.decided_by}, {formatDateTime(link.decided_at)}
            {link.decision_count > 1 ? ` (${link.decision_count} decisions on record)` : ''}
          </span>
        )}
      </div>
    </article>
  )
}

const SHOWN_AT_FIRST = 3
const RANK: Record<Strength, number> = { strong: 0, moderate: 1, weak: 2 }

type Group = { key: string; title: string; text: string; links: Link[] }

// One group per statement item. Inside a group the trained ranker orders the links (its scores only mean something
// between candidates of the same statement). The groups themselves are ordered by the hand-set score, which can be compared across statements.
function groupLinks(links: Link[]): Group[] {
  const groups = new Map<string, Group>()
  for (const link of links) {
    const key = link.observation_a_id ?? link.id
    const group = groups.get(key) ?? { key, title: link.labels.a.title, text: link.labels.a.text, links: [] }
    group.links.push(link)
    groups.set(key, group)
  }
  const list = [...groups.values()]
  for (const g of list) g.links.sort((x, y) => RANK[x.strength] - RANK[y.strength] || (y.rank_score ?? y.score) - (x.rank_score ?? x.score))
  return list.sort((x, y) => RANK[x.links[0].strength] - RANK[y.links[0].strength] || y.links[0].score - x.links[0].score)
}

function LinkGroup({ caseId, group, canReview, pending, onDecide }: {
  caseId: string
  group: Group
  canReview: boolean
  pending: boolean
  onDecide: (linkId: string, decision: 'relevant' | 'irrelevant') => void
}) {
  const [all, setAll] = useState(false)
  const visible = all ? group.links : group.links.slice(0, SHOWN_AT_FIRST)
  const hidden = group.links.length - visible.length
  return (
    <section className="space-y-2">
      <header className="rounded-md bg-raised px-3 py-2">
        <p className="text-xs uppercase tracking-wide text-muted">Statement · {group.title}</p>
        <p className="text-ink">
          &ldquo;{group.text}&rdquo; <span className="text-sm text-muted">· {group.links.length} possible match{group.links.length === 1 ? '' : 'es'}</span>
        </p>
      </header>
      {visible.map((link) => (
        <LinkCard key={link.id} caseId={caseId} link={link} canReview={canReview} pending={pending} onDecide={(d) => onDecide(link.id, d)} />
      ))}
      {group.links.length > SHOWN_AT_FIRST && (
        <button type="button" onClick={() => setAll(!all)} className="text-sm font-medium text-brand-400 hover:underline">
          {all ? 'Show fewer' : `Show ${hidden} more`}
        </button>
      )}
    </section>
  )
}

export type LinkFilter = 'all' | 'waiting' | 'accepted'
const FILTERS: { key: LinkFilter; name: string }[] = [
  { key: 'all', name: 'All' },
  { key: 'waiting', name: 'Waiting for you' },
  { key: 'accepted', name: 'Accepted' },
]

function LinksList({ caseId, canReview, closed, initialFilter }: { caseId: string; canReview: boolean; closed: boolean; initialFilter: LinkFilter }) {
  const links = useLinks(caseId)
  const refresh = useRefreshLinks(caseId)
  const review = useReviewLink(caseId)
  const [showRejected, setShowRejected] = useState(false)
  const [filter, setFilter] = useState<LinkFilter>(initialFilter)

  if (links.isPending) return <p className="text-muted">Loading links…</p>
  if (links.isError) return <p className="text-red-300">{links.error.message}</p>

  const all = links.data
  const shown = all.filter((l) =>
    filter === 'accepted' ? l.decision === 'relevant' : filter === 'waiting' ? l.decision === null : showRejected || !isRejected(l),
  )
  const rejectedCount = all.filter(isRejected).length
  const canDecide = canReview && !closed
  const error = review.error ?? refresh.error

  return (
    <div>
      <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
        <p className="text-sm text-muted">Suggestions only. You accept or reject each one.</p>
        {canDecide && (
          <button
            type="button"
            disabled={refresh.isPending}
            onClick={() => refresh.mutate()}
            className="flex items-center gap-1.5 rounded-md border border-line-strong bg-panel px-3 py-2 text-sm font-medium text-body hover:bg-raised disabled:opacity-60"
          >
            <RefreshCw className={`size-4 ${refresh.isPending ? 'animate-spin' : ''}`} aria-hidden />
            Find links again
          </button>
        )}
      </div>

      {error && (
        <p role="alert" className="mb-4 rounded-md bg-red-950 px-3 py-2 text-sm text-red-200">
          {error.message}
        </p>
      )}

      {all.length === 0 ? (
        <div className="rounded-xl border border-dashed border-line-strong bg-panel p-10 text-center text-muted">
          No links yet. Add a statement and a video or picture, and wait until both say Ready. Then links are
          suggested by themselves. A link needs a matching description, like the same colour of the same thing.
        </div>
      ) : (
        <>
          <div className="mb-3 flex flex-wrap items-center gap-4 text-sm text-body">
            <span className="flex gap-1">
              {FILTERS.map((f) => (
                <button
                  key={f.key}
                  type="button"
                  onClick={() => setFilter(f.key)}
                  className={`rounded-full border px-3 py-1 ${filter === f.key ? 'border-brand-400 bg-raised text-ink' : 'border-line text-muted hover:bg-raised'}`}
                >
                  {f.name}
                </button>
              ))}
            </span>
            <span>
              {filter === 'accepted'
                ? `${shown.length} accepted link${shown.length === 1 ? '' : 's'}`
                : filter === 'waiting'
                  ? `${shown.length} waiting for you`
                  : `${shown.length} possible link${shown.length === 1 ? '' : 's'} · ${all.filter((l) => l.decision === 'relevant').length} accepted`}
            </span>
            {filter === 'all' && rejectedCount > 0 && (
              <label className="flex items-center gap-1.5 text-muted">
                <input type="checkbox" checked={showRejected} onChange={(e) => setShowRejected(e.target.checked)} />
                Show {rejectedCount} rejected
              </label>
            )}
          </div>
          {shown.length === 0 && (
            <p className="rounded-xl border border-dashed border-line-strong bg-panel p-6 text-center text-muted">
              {filter === 'accepted' ? 'You have not accepted any link yet.' : 'Nothing is waiting for you.'}
            </p>
          )}
          <div className="space-y-6">
            {groupLinks(shown).map((group) => (
              <LinkGroup
                key={group.key}
                caseId={caseId}
                group={group}
                canReview={canDecide}
                pending={review.isPending}
                onDecide={(linkId, decision) => review.mutate({ linkId, decision })}
              />
            ))}
          </div>
        </>
      )}
    </div>
  )
}

// One tab: search at the top, all the links below it.
export function LinksTab({ caseId, canReview, canSearch, closed, initialFilter = 'all' }: { caseId: string; canReview: boolean; canSearch: boolean; closed: boolean; initialFilter?: LinkFilter }) {
  return (
    <div className="space-y-8">
      <SearchPanel caseId={caseId} canSearch={canSearch} canReview={canReview} />
      <div>
        <h2 className="mb-3 text-sm font-medium uppercase tracking-wide text-muted">All links</h2>
        <LinksList caseId={caseId} canReview={canReview} closed={closed} initialFilter={initialFilter} />
      </div>
    </div>
  )
}
