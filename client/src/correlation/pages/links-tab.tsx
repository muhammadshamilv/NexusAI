import { CircleAlert, Eye, RefreshCw } from 'lucide-react'
import { useState } from 'react'
import { SearchPanel } from '../../search/pages/search-tab.tsx'
import { ReasonLine } from './reason-line.tsx'
import { SeeIt, SeeScene } from './see-it.tsx'
import { TONES } from '../../evidence/config/utils.ts'
import { formatDateTime } from '../../cases/config/utils.ts'
import { useLinks, useRefreshLinks, useReviewLink, useReviewLinks, useScenes } from '../config/hooks.ts'
import type { Link, Scene, Strength } from '../config/models.ts'
import { isRejected, STRENGTH_STYLE, STRENGTH_WORD, timeRange } from '../config/utils.ts'

function LinkCard({ caseId, link, canReview, pending, onDecide, showStatement = false }: {
  caseId: string
  link: Link
  showStatement?: boolean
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

      {showStatement && (
        <p className="mb-2 text-sm text-ink">
          <span className="text-xs uppercase tracking-wide text-muted">Statement says </span>
          &ldquo;{link.labels.a.text}&rdquo;
        </p>
      )}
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

type ShownScene = { scene: Scene; links: Link[]; details: string[] }

const SCENES_AT_FIRST = 3

// One short line for one match inside a scene. The reasons wait behind "Why".
function SceneRow({ link, tone, canReview, pending, onDecide }: {
  link: Link
  tone: number
  canReview: boolean // true only while the person has chosen to decide one by one
  pending: boolean
  onDecide: (decision: 'relevant' | 'irrelevant') => void
}) {
  const accepted = link.decision === 'relevant'
  const rejected = isRejected(link)
  return (
    <li className="rounded-md bg-page px-3 py-2 text-sm">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <span className={`size-2.5 rounded-full ${TONES[tone % TONES.length].dot}`} aria-hidden />
        <span className="text-ink">&ldquo;{link.labels.a.text}&rdquo;</span>
        <span className="text-muted">→ {link.labels.b.summary}</span>
        <span className={`rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${STRENGTH_STYLE[link.strength]}`}>{STRENGTH_WORD[link.strength]}</span>
        <span className="text-xs text-muted">{accepted ? 'Accepted' : rejected ? 'Rejected' : 'Suggestion'}</span>
        {canReview && (
          <span className="ml-auto flex gap-1.5">
            <button
              type="button"
              disabled={pending || accepted}
              onClick={() => onDecide('relevant')}
              className="rounded-md bg-emerald-700 px-2.5 py-1 text-xs font-medium text-white hover:bg-emerald-600 disabled:opacity-50"
            >
              Accept
            </button>
            <button
              type="button"
              disabled={pending || rejected}
              onClick={() => onDecide('irrelevant')}
              className="rounded-md border border-line-strong px-2.5 py-1 text-xs font-medium text-body hover:bg-raised disabled:opacity-50"
            >
              Reject
            </button>
          </span>
        )}
      </div>
      <details className="mt-1">
        <summary className="cursor-pointer text-xs text-muted hover:text-body">Why</summary>
        <ul className="mt-1.5 space-y-1.5">
          {link.reasons.map((reason) => (
            <ReasonLine key={`${reason.code}-${reason.text}`} reason={reason} />
          ))}
        </ul>
      </details>
    </li>
  )
}

// Details of one statement that match the same moment of one video. One button plays it with every matched thing boxed,
// and one Accept or Reject decides the whole scene. "Decide one by one" shows a button on each line instead.
function SceneCard({ caseId, shown, canReview, pending, onDecideMany, onDecide }: {
  caseId: string
  shown: ShownScene
  canReview: boolean
  pending: boolean
  onDecideMany: (linkIds: string[], decision: 'relevant' | 'irrelevant') => void
  onDecide: (linkId: string, decision: 'relevant' | 'irrelevant') => void
}) {
  const { scene, links, details } = shown
  const first = links[0]
  const when = timeRange(scene.starts_at, scene.ends_at)
  const [seeing, setSeeing] = useState(false)
  const [oneByOne, setOneByOne] = useState(false)
  // One box for each thing seen. Its label is every statement phrase that matched it.
  const things = new Map<string, Link[]>()
  for (const link of links) things.set(link.observation_b_id ?? link.id, [...(things.get(link.observation_b_id ?? link.id) ?? []), link])
  const toneOf = new Map([...things.keys()].map((id, i) => [id, i]))
  const boxes = [...things.entries()].map(([id, ls]) => ({
    observationId: ls[0].observation_b_id,
    label: [...new Set(ls.map((l) => l.labels.a.text))].join(' + '),
    id,
  }))
  const ids = links.map((l) => l.id)
  const accepted = links.filter((l) => l.decision === 'relevant').length
  const status = accepted === links.length ? 'Scene accepted' : accepted > 0 ? `${accepted} of ${links.length} accepted` : 'Suggestion only, not confirmed'
  return (
    <section className={`space-y-3 rounded-xl border p-3 ${accepted === links.length ? 'border-emerald-500/60 bg-raised/40' : 'border-brand-400/40 bg-raised/40'}`}>
      <header className="px-1">
        <p className="text-xs uppercase tracking-wide text-muted">
          Scene · {first.labels.a.title} with {first.labels.b.title}
          {when ? ` · ${when}` : ''}
        </p>
        <p className="text-ink">{details.map((d) => `“${d}”`).join(' · ')}</p>
      </header>
      <div className="flex flex-wrap items-center gap-2 px-1">
        <button
          type="button"
          onClick={() => setSeeing(!seeing)}
          className="flex items-center gap-1.5 rounded-md border border-brand-400/50 px-3 py-1.5 text-sm font-medium text-brand-300 hover:bg-raised"
        >
          <Eye className="size-4" aria-hidden /> {seeing ? 'Hide the scene' : 'See the whole scene'}
        </button>
        {canReview && (
          <>
            <button
              type="button"
              disabled={pending || accepted === links.length}
              onClick={() => onDecideMany(ids, 'relevant')}
              className="rounded-md bg-emerald-700 px-3 py-1.5 text-sm font-medium text-white hover:bg-emerald-600 disabled:opacity-50"
            >
              Accept scene
            </button>
            <button
              type="button"
              disabled={pending}
              onClick={() => onDecideMany(ids, 'irrelevant')}
              className="rounded-md border border-line-strong px-3 py-1.5 text-sm font-medium text-body hover:bg-raised disabled:opacity-50"
            >
              Reject scene
            </button>
            <button type="button" onClick={() => setOneByOne(!oneByOne)} className="text-sm font-medium text-brand-400 hover:underline">
              {oneByOne ? 'Decide the scene as one' : 'Decide one by one'}
            </button>
          </>
        )}
        <span className="text-xs text-muted">{status}</span>
      </div>
      {seeing && (
        <div className="rounded-md bg-page p-3">
          <SeeScene caseId={caseId} evidenceId={first.evidence_b_id} things={boxes} />
        </div>
      )}
      <ul className="space-y-1.5">
        {links.map((link) => (
          <SceneRow
            key={link.id}
            link={link}
            tone={toneOf.get(link.observation_b_id ?? link.id) ?? 0}
            canReview={canReview && oneByOne}
            pending={pending}
            onDecide={(d) => onDecide(link.id, d)}
          />
        ))}
      </ul>
    </section>
  )
}

// Keep only the scenes that still have two different details after the filter and the rejected links are applied.
function showScenes(scenes: Scene[], links: Link[]): ShownScene[] {
  const byId = new Map(links.map((l) => [l.id, l]))
  const result: ShownScene[] = []
  for (const scene of scenes) {
    const inScene = scene.link_ids.map((id) => byId.get(id)).filter((l): l is Link => !!l)
    const details = [...new Set(inScene.map((l) => l.labels.a.text))]
    if (new Set(inScene.map((l) => l.observation_a_id)).size >= 2) result.push({ scene, links: inScene, details })
  }
  return result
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
  const scenesQuery = useScenes(caseId)
  const refresh = useRefreshLinks(caseId)
  const review = useReviewLink(caseId)
  const reviewMany = useReviewLinks(caseId)
  const [showRejected, setShowRejected] = useState(false)
  const [filter, setFilter] = useState<LinkFilter>(initialFilter)
  const [moreScenes, setMoreScenes] = useState(false)
  const [showSingles, setShowSingles] = useState(false)

  if (links.isPending) return <p className="text-muted">Loading links…</p>
  if (links.isError) return <p className="text-red-300">{links.error.message}</p>

  const all = links.data
  const shown = all.filter((l) =>
    filter === 'accepted' ? l.decision === 'relevant' : filter === 'waiting' ? l.decision === null : showRejected || !isRejected(l),
  )
  const rejectedCount = all.filter(isRejected).length
  const canDecide = canReview && !closed
  const scenes = showScenes(scenesQuery.data ?? [], shown)
  const shownScenes = moreScenes ? scenes : scenes.slice(0, SCENES_AT_FIRST)
  const inScenes = new Set(scenes.flatMap((s) => s.links.map((l) => l.id)))
  const singles = shown.filter((l) => !inScenes.has(l.id))
  const strongSingles = singles.filter((l) => l.strength === 'strong').length
  // With scenes on top, single details wait behind one button. With no scene there is nothing to hide them for.
  const singlesOpen = scenes.length === 0 || showSingles
  const error = review.error ?? reviewMany.error ?? refresh.error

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
          {scenes.length > 0 && (
            <div className="mb-6 space-y-3">
              <h3 className="text-sm font-medium uppercase tracking-wide text-muted">
                Best matches · {scenes.length} scene{scenes.length === 1 ? '' : 's'} where several details agree
              </h3>
              {shownScenes.map((s) => (
                <SceneCard
                  key={s.scene.id}
                  caseId={caseId}
                  shown={s}
                  canReview={canDecide}
                  pending={review.isPending || reviewMany.isPending}
                  onDecideMany={(linkIds, decision) => reviewMany.mutate({ linkIds, decision })}
                  onDecide={(linkId, decision) => review.mutate({ linkId, decision })}
                />
              ))}
              {scenes.length > SCENES_AT_FIRST && (
                <button type="button" onClick={() => setMoreScenes(!moreScenes)} className="text-sm font-medium text-brand-400 hover:underline">
                  {moreScenes ? 'Show fewer scenes' : `Show ${scenes.length - SCENES_AT_FIRST} more scenes`}
                </button>
              )}
            </div>
          )}
          {scenes.length > 0 && singles.length > 0 && (
            <button
              type="button"
              onClick={() => setShowSingles(!showSingles)}
              className="mb-4 rounded-md border border-line-strong bg-panel px-3 py-2 text-sm font-medium text-body hover:bg-raised"
            >
              {showSingles ? 'Hide' : 'Show'} {singles.length} single-detail match{singles.length === 1 ? '' : 'es'}
              {strongSingles > 0 ? ` (${strongSingles} strong)` : ''}
            </button>
          )}
          {singlesOpen && (
            <div className="space-y-6">
              {groupLinks(singles).map((group) => (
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
          )}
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
