import { Eye, Search } from 'lucide-react'
import { useState } from 'react'
import { STRENGTH_STYLE, STRENGTH_WORD, timeRange } from '../../correlation/config/utils.ts'
import { ReasonLine } from '../../correlation/pages/reason-line.tsx'
import { SeeIt, SeeScene } from '../../correlation/pages/see-it.tsx'
import { TONES } from '../../evidence/config/utils.ts'
import { useSearch, useSearchFeedback, useSearchHelp } from '../config/hooks.ts'
import type { CombinedResult, FeedbackDecision, SearchHelp, SearchResult } from '../config/models.ts'

// Shown only while a case has nothing to suggest from yet.
const EXAMPLES = ['person in a blue hoodie', 'black backpack', 'white car', 'person in a red top and black trousers']

const DECISIONS: { key: FeedbackDecision; name: string }[] = [
  { key: 'relevant', name: 'Accept' },
  { key: 'irrelevant', name: 'Reject' },
  { key: 'needs_review', name: 'Needs review' },
]

function Feedback({ caseId, searchId, observationId, onDecided }: { caseId: string; searchId: string; observationId: string; onDecided: (d: FeedbackDecision) => void }) {
  const send = useSearchFeedback(caseId)
  const [note, setNote] = useState('')
  const [withNote, setWithNote] = useState(false)
  const [chosen, setChosen] = useState<FeedbackDecision | null>(null)
  return (
    <>
      {DECISIONS.map((d) => (
        <button
          key={d.key}
          type="button"
          disabled={send.isPending || chosen === d.key}
          onClick={() =>
            send.mutate({ searchId, observation_id: observationId, decision: d.key, note }, { onSuccess: () => { setChosen(d.key); onDecided(d.key) } })
          }
          className={`rounded-md px-3 py-1.5 text-sm font-medium disabled:opacity-50 ${
            d.key === 'relevant' ? 'bg-emerald-700 text-white hover:bg-emerald-600' : 'border border-line-strong text-body hover:bg-raised'
          }`}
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
      {chosen && <span className="text-muted">{chosen === 'relevant' ? 'Accepted. It is on the Findings tab.' : 'Saved'}</span>}
      {send.isError && <span className="text-red-300">{send.error.message}</span>}
    </>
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
      <div className="mt-4 flex flex-wrap items-center gap-2">
        <button
          type="button"
          onClick={() => setSeeing(!seeing)}
          className="flex items-center gap-1.5 rounded-md border border-brand-400/50 px-3 py-1.5 text-sm font-medium text-brand-300 hover:bg-raised"
        >
          <Eye className="size-4" aria-hidden /> {seeing ? 'Hide' : 'See it'}
        </button>
        {canReview && searchId && <Feedback caseId={caseId} searchId={searchId} observationId={r.observation_id} onDecided={setDecision} />}
      </div>
    </article>
  )
}


// Things of one sentence found together. One Accept or Reject decides both, and one video shows both boxed.
function CombinedCard({ caseId, c, searchId, canReview }: { caseId: string; c: CombinedResult; searchId: string | null; canReview: boolean }) {
  const send = useSearchFeedback(caseId)
  const [seeing, setSeeing] = useState(false)
  const [chosen, setChosen] = useState<FeedbackDecision | null>(null)
  const when = timeRange(c.starts_at, c.ends_at)
  async function decide(decision: FeedbackDecision) {
    if (!searchId) return
    for (const part of c.parts) await send.mutateAsync({ searchId, observation_id: part.observation_id, decision, note: '' })
    setChosen(decision)
  }
  return (
    <article className={`space-y-3 rounded-xl border border-brand-400/40 bg-raised/40 p-3 ${chosen === 'irrelevant' ? 'opacity-50' : ''}`} aria-label="Found together">
      <header className="px-1">
        <p className="text-xs uppercase tracking-wide text-muted">
          {c.evidence.kind === 'image' ? 'Picture' : 'Video'} · {c.evidence.title}
          {when ? ` · ${when}` : ''}
        </p>
        <p className="text-ink">{c.parts.map((p) => p.summary).join(' + ')}</p>
      </header>
      <div className="flex flex-wrap items-center gap-2 px-1">
        <button
          type="button"
          onClick={() => setSeeing(!seeing)}
          className="flex items-center gap-1.5 rounded-md border border-brand-400/50 px-3 py-1.5 text-sm font-medium text-brand-300 hover:bg-raised"
        >
          <Eye className="size-4" aria-hidden /> {seeing ? 'Hide the scene' : 'See the whole scene'}
        </button>
        {canReview && searchId && (
          <>
            <button
              type="button"
              disabled={send.isPending || chosen === 'relevant'}
              onClick={() => void decide('relevant')}
              className="rounded-md bg-emerald-700 px-3 py-1.5 text-sm font-medium text-white hover:bg-emerald-600 disabled:opacity-50"
            >
              Accept scene
            </button>
            <button
              type="button"
              disabled={send.isPending || chosen === 'irrelevant'}
              onClick={() => void decide('irrelevant')}
              className="rounded-md border border-line-strong px-3 py-1.5 text-sm font-medium text-body hover:bg-raised disabled:opacity-50"
            >
              Reject scene
            </button>
          </>
        )}
        <span className="text-xs text-muted">{chosen === 'relevant' ? 'Accepted. Both are on the Findings tab.' : chosen ? 'Saved' : 'Suggestion only, not confirmed'}</span>
        {send.isError && <span className="text-sm text-red-300">{send.error.message}</span>}
      </div>
      {seeing && (
        <div className="rounded-md bg-page p-3">
          <SeeScene caseId={caseId} evidenceId={c.evidence_id} things={c.parts.map((p) => ({ observationId: p.observation_id, label: p.summary }))} />
        </div>
      )}
      <ul className="space-y-1.5">
        {c.parts.map((p, i) => (
          <li key={p.observation_id} className="rounded-md bg-page px-3 py-2 text-sm">
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
              <span className={`size-2.5 rounded-full ${TONES[i % TONES.length].dot}`} aria-hidden />
              <span className="text-ink">{p.summary}</span>
              <span className={`rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${STRENGTH_STYLE[p.strength]}`}>{STRENGTH_WORD[p.strength]}</span>
            </div>
            <details className="mt-1">
              <summary className="cursor-pointer text-xs text-muted hover:text-body">Why</summary>
              <ul className="mt-1.5 space-y-1.5">
                {p.reasons.map((reason) => (
                  <ReasonLine key={`${reason.code}-${reason.text}`} reason={reason} />
                ))}
              </ul>
            </details>
          </li>
        ))}
      </ul>
    </article>
  )
}

const chip = 'rounded-full border border-line-strong px-3 py-1 text-body hover:bg-raised disabled:opacity-50'

// Made from this case, so nobody has to read a statement to know what to type.
function Suggestions({ help, disabled, onPick }: { help: SearchHelp | undefined; disabled: boolean; onPick: (q: string) => void }) {
  if (!help || (help.buttons.length === 0 && help.summary.length === 0)) {
    return (
      <div className="mt-2 flex flex-wrap gap-2 text-sm">
        {EXAMPLES.map((e) => (
          <button key={e} type="button" disabled={disabled} onClick={() => onPick(e)} className="rounded-full border border-line px-3 py-1 text-muted hover:bg-raised">
            {e}
          </button>
        ))}
      </div>
    )
  }
  return (
    <div className="mt-3 space-y-4 text-sm">
      {help.buttons.length > 0 && (
        <div>
          <p className="mb-1.5 text-xs uppercase tracking-wide text-muted">From this case</p>
          <div className="flex flex-wrap gap-2">
            {help.buttons.map((b) => (
              <button key={b.query} type="button" disabled={disabled} onClick={() => onPick(b.query)} className={chip}>
                {b.query}
              </button>
            ))}
          </div>
        </div>
      )}
      {(help.summary.length > 0 || help.not_seen.length > 0) && (
        <div>
          <p className="mb-1.5 text-xs uppercase tracking-wide text-muted">What is in this case</p>
          <div className="divide-y divide-line rounded-xl border border-line bg-panel px-4">
            {help.summary.map((g) => (
              <div key={g.group} className="flex flex-wrap items-center justify-between gap-2 py-2.5">
                <span className="text-ink">{g.group}</span>
                <span className="flex flex-wrap gap-1.5">
                  {g.items.map((i) => (
                    <button key={i.query} type="button" disabled={disabled} onClick={() => onPick(i.query)} className={chip}>
                      {i.label} {i.count}
                    </button>
                  ))}
                  {g.unreadable > 0 && <span className="px-2 py-1 text-muted">colour not readable {g.unreadable}</span>}
                </span>
              </div>
            ))}
            {help.not_seen.length > 0 && (
              <div className="flex flex-wrap items-center justify-between gap-2 py-2.5">
                <span className="text-ink">Said but not seen</span>
                <span className="flex flex-wrap gap-1.5">
                  {help.not_seen.map((n) => (
                    <button
                      key={n.query}
                      type="button"
                      title={`Said by ${n.said_by}`}
                      disabled={disabled}
                      onClick={() => onPick(n.query)}
                      className="rounded-full bg-amber-950 px-3 py-1 text-amber-300 hover:bg-amber-900 disabled:opacity-50"
                    >
                      {n.query}
                    </button>
                  ))}
                </span>
              </div>
            )}
          </div>
          <p className="mt-1.5 text-xs text-muted">Counts are what the computer found. One car can be counted twice.</p>
        </div>
      )}
    </div>
  )
}

export function SearchPanel({ caseId, canSearch, canReview }: { caseId: string; canSearch: boolean; canReview: boolean }) {
  const search = useSearch(caseId)
  const help = useSearchHelp(caseId)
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
      <Suggestions help={help.data} disabled={!canSearch} onPick={run} />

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
          {answer.combined.length > 0 && (
            <>
              <p className="text-sm font-medium uppercase tracking-wide text-muted">
                Best matches · {answer.combined.length} found together at the same moment
              </p>
              {answer.combined.map((c) => (
                <CombinedCard key={c.parts.map((p) => p.observation_id).join('-')} caseId={caseId} c={c} searchId={answer.search_id} canReview={canReview} />
              ))}
            </>
          )}
          {answer.results.length > 0 && (
            <p className="text-sm text-muted">
              {answer.combined.length > 0 ? 'Other matches, one thing each: ' : ''}
              {answer.results.length} possible match{answer.results.length === 1 ? '' : 'es'}, best first. Suggestions, not facts.
            </p>
          )}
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
