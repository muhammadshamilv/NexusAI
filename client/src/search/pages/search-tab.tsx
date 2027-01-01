import { Eye, Search } from 'lucide-react'
import { useState } from 'react'
import { STRENGTH_STYLE, STRENGTH_WORD, timeRange } from '../../correlation/config/utils.ts'
import { ReasonLine } from '../../correlation/pages/reason-line.tsx'
import { SeeIt } from '../../correlation/pages/see-it.tsx'
import { useSearch, useSearchFeedback } from '../config/hooks.ts'
import type { FeedbackDecision, SearchResult } from '../config/models.ts'

const EXAMPLES = ['person in a blue hoodie', 'black backpack', 'white car', 'person in a red top and black trousers']

const DECISIONS: { key: FeedbackDecision; name: string }[] = [
  { key: 'relevant', name: 'Relevant' },
  { key: 'irrelevant', name: 'Irrelevant' },
  { key: 'needs_review', name: 'Needs review' },
]

function Feedback({ caseId, searchId, observationId, onDecided }: { caseId: string; searchId: string; observationId: string; onDecided: (d: FeedbackDecision) => void }) {
  const send = useSearchFeedback(caseId)
  const [note, setNote] = useState('')
  const [withNote, setWithNote] = useState(false)
  const [chosen, setChosen] = useState<FeedbackDecision | null>(null)
  return (
    <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-line pt-3 text-sm">
      <span className="text-muted">Useful?</span>
      {DECISIONS.map((d) => (
        <button
          key={d.key}
          type="button"
          disabled={send.isPending}
          onClick={() =>
            send.mutate({ searchId, observation_id: observationId, decision: d.key, note }, { onSuccess: () => { setChosen(d.key); onDecided(d.key) } })
          }
          className={`rounded-md border px-2.5 py-0.5 ${chosen === d.key ? 'border-brand-400 bg-raised text-ink' : 'border-line-strong text-body hover:bg-raised'} disabled:opacity-60`}
        >
          {d.name}
        </button>
      ))}
      {!withNote ? (
        <button type="button" onClick={() => setWithNote(true)} className="text-muted hover:text-ink">
          + note
        </button>
      ) : (
        <input aria-label="Optional note" value={note} onChange={(e) => setNote(e.target.value)} maxLength={500} placeholder="Note" className="min-w-40 flex-1 rounded-md border border-line-strong px-3 py-0.5" />
      )}
      {chosen && <span className="text-muted">Saved</span>}
      {send.isError && <span className="text-red-300">{send.error.message}</span>}
    </div>
  )
}

function ResultCard({ caseId, r, searchId, canReview }: { caseId: string; r: SearchResult; searchId: string | null; canReview: boolean }) {
  const [seeing, setSeeing] = useState(false)
  const [decision, setDecision] = useState<FeedbackDecision | null>(null)
  const when = timeRange(r.starts_at, r.ends_at)
  return (
    <article className={`rounded-xl border border-dashed border-line-strong bg-panel p-4 ${decision === 'irrelevant' ? 'opacity-50' : ''}`} aria-label={`${STRENGTH_WORD[r.strength]} match`}>
      <div className="mb-3 flex items-center gap-2">
        <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${STRENGTH_STYLE[r.strength]}`}>
          {STRENGTH_WORD[r.strength]}
        </span>
      </div>
      <div className="rounded-md bg-page p-3 text-sm">
        <p className="text-xs uppercase tracking-wide text-muted">
          {r.evidence.kind === 'image' ? 'Picture' : 'Video'} · {r.evidence.title}
        </p>
        <p className="mt-1 text-ink">{r.summary}</p>
        {when && <p className="text-muted">{when}</p>}
      </div>
      <p className="mb-1.5 mt-4 text-xs font-medium uppercase tracking-wide text-muted">Why</p>
      <ul className="space-y-1.5">
        {r.reasons.map((reason) => (
          <ReasonLine key={`${reason.code}-${reason.text}`} reason={reason} />
        ))}
      </ul>
      {seeing && (
        <div className="mt-4 rounded-md bg-page p-3">
          <SeeIt caseId={caseId} observationId={r.observation_id} evidenceId={r.evidence_id} />
        </div>
      )}
      <button
        type="button"
        onClick={() => setSeeing(!seeing)}
        className="mt-4 flex items-center gap-1.5 rounded-md border border-brand-400/50 px-3 py-1.5 text-sm font-medium text-brand-300 hover:bg-raised"
      >
        <Eye className="size-4" aria-hidden /> {seeing ? 'Hide' : 'See it'}
      </button>
      {canReview && searchId && <Feedback caseId={caseId} searchId={searchId} observationId={r.observation_id} onDecided={setDecision} />}
    </article>
  )
}

export function SearchPanel({ caseId, canSearch, canReview }: { caseId: string; canSearch: boolean; canReview: boolean }) {
  const search = useSearch(caseId)
  const [query, setQuery] = useState('')
  const [kind, setKind] = useState<'video' | 'image' | null>(null)
  const answer = search.data

  function run(text: string) {
    if (!text.trim()) return
    setQuery(text)
    search.mutate({ query: text.trim(), kind })
  }

  return (
    <div>
      <form
        onSubmit={(e) => {
          e.preventDefault()
          run(query)
        }}
        className="flex flex-wrap gap-2"
      >
        <input
          value={query}
          maxLength={300}
          disabled={!canSearch}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="person in a blue hoodie with a black backpack"
          aria-label="What to search for"
          className="min-w-[18rem] flex-1 rounded-md border border-line-strong bg-raised px-3 py-2 text-ink"
        />
        <select
          value={kind ?? ''}
          onChange={(e) => setKind((e.target.value || null) as 'video' | 'image' | null)}
          aria-label="Kind of evidence"
          className="rounded-md border border-line-strong bg-raised px-3 py-2 text-body"
        >
          <option value="">Videos and pictures</option>
          <option value="video">Videos only</option>
          <option value="image">Pictures only</option>
        </select>
        <button type="submit" disabled={!canSearch || search.isPending || !query.trim()}
          className="flex items-center gap-1.5 rounded-md bg-emerald-700 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-600 disabled:opacity-50">
          <Search className="size-4" aria-hidden /> Search
        </button>
      </form>
      <div className="mt-2 flex flex-wrap gap-2 text-sm">
        {EXAMPLES.map((e) => (
          <button key={e} type="button" disabled={!canSearch} onClick={() => run(e)} className="rounded-full border border-line px-3 py-1 text-muted hover:bg-raised">
            {e}
          </button>
        ))}
      </div>

      {search.isError && <p className="mt-4 text-red-300">{search.error.message}</p>}
      {answer && (
        <div className="mt-5 space-y-3">
          {answer.understood && (
            <p className="text-sm text-body">
              Looking for: <strong className="text-ink">{answer.understood}</strong>
            </p>
          )}
          {answer.unread.map((note) => (
            <p key={note} className="text-sm text-amber-300">
              Note: {note}.
            </p>
          ))}
          {answer.notice && <p className="text-sm text-muted">{answer.notice}</p>}
          {answer.message && <p className="rounded-lg border border-line bg-panel p-4 text-muted">{answer.message}</p>}
          {answer.results.length > 0 && <p className="text-sm text-muted">{answer.results.length} possible match{answer.results.length === 1 ? '' : 'es'}, best first. Suggestions, not facts.</p>}
          {answer.results.map((r) => (
            <ResultCard key={r.observation_id} caseId={caseId} r={r} searchId={answer.search_id} canReview={canReview} />
          ))}
          <button type="button" onClick={() => search.reset()} className="text-sm font-medium text-brand-400 hover:underline">
            Clear search
          </button>
        </div>
      )}
    </div>
  )
}
