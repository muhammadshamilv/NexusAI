import { useState } from 'react'
import { useCheckSummary, useNextCheck, useRecordCheck } from '../config/hooks.ts'
import type { CheckSummary } from '../config/models.ts'
import { PART_WORDS, percentWords, PICKABLE } from '../config/utils.ts'
import { Crop } from './crop.tsx'

function Summary({ s }: { s: CheckSummary }) {
  const parts = Object.entries(s.by_part).filter(([, t]) => t.checked > 0)
  const colours = Object.entries(s.by_read_colour)
  return (
    <aside className="rounded-xl border border-line bg-panel p-4 text-sm">
      <p className="text-xs font-medium uppercase tracking-wide text-muted">How the colour reader is doing</p>
      <p className="mt-2 text-lg text-ink">{percentWords(s.all)}</p>
      {s.unclear > 0 && <p className="text-muted">{s.unclear} skipped as &ldquo;can&rsquo;t tell&rdquo;</p>}
      {parts.length > 0 && (
        <ul className="mt-3 space-y-1 text-body">
          {parts.map(([name, t]) => (
            <li key={name}>
              {PART_WORDS[name as keyof typeof PART_WORDS]}: {percentWords(t)}
            </li>
          ))}
        </ul>
      )}
      {colours.length > 0 && (
        <>
          <p className="mb-1 mt-3 text-xs font-medium uppercase tracking-wide text-muted">When it said&hellip;</p>
          <ul className="space-y-1 text-body">
            {colours.map(([name, t]) => (
              <li key={name}>
                {name}: {percentWords(t)}
              </li>
            ))}
          </ul>
        </>
      )}
      {s.common_mistakes.length > 0 && (
        <>
          <p className="mb-1 mt-3 text-xs font-medium uppercase tracking-wide text-muted">Most common mistakes</p>
          <ul className="space-y-1 text-body">
            {s.common_mistakes.map((m) => (
              <li key={`${m.read}-${m.really}`}>
                said {m.read}, really {m.really} ({m.count})
              </li>
            ))}
          </ul>
        </>
      )}
      {s.all.checked < 50 && <p className="mt-3 text-muted">Aim for about 50 checks for a number you can trust.</p>}
    </aside>
  )
}

export function CheckColoursTab({ caseId, canReview, closed }: { caseId: string; canReview: boolean; closed: boolean }) {
  const next = useNextCheck(caseId)
  const summary = useCheckSummary(caseId)
  const record = useRecordCheck(caseId)
  const [picking, setPicking] = useState(false)
  const item = next.data?.item ?? null
  const canDecide = canReview && !closed

  function answer(verdict: 'right' | 'wrong' | 'unclear', correct?: string) {
    if (!item) return
    record.mutate(
      { observation_id: item.observation.id, part: item.part, verdict, correct_value: correct },
      { onSuccess: () => setPicking(false) },
    )
  }

  return (
    <div>
      <p className="mb-4 max-w-2xl text-sm text-muted">
        Here you check the computer&rsquo;s colour reading, one at a time. Look at the picture. The dashed outline is the
        part it looked at. Say whether the colour it named is right. Your answer counts twice: it measures how good the
        computer is, and it <strong>corrects that person or thing everywhere</strong>, including in the links. The
        links update straight away. Pressing &ldquo;Can&rsquo;t tell&rdquo; changes nothing.
      </p>
      <div className="grid gap-4 lg:grid-cols-[1fr_20rem]">
        <div className="rounded-xl border border-line bg-panel p-4">
          {next.isPending && <p className="text-muted">Finding one to check…</p>}
          {next.isError && <p className="text-red-300">{next.error.message}</p>}
          {next.isSuccess && !item && (
            <p className="text-muted">
              Nothing left to check. Colours the computer could not read (&ldquo;unknown&rdquo;) are not offered. Add
              and read more videos or pictures to check more.
            </p>
          )}
          {item && (
            <div className="grid gap-4 md:grid-cols-[auto_1fr]">
              <Crop key={`${item.observation.id}-${item.part}`} caseId={caseId} o={item.observation} part={item.part} />
              <div>
                <p className="text-xs uppercase tracking-wide text-muted">
                  {item.observation.object_class} · {item.left} left to check
                </p>
                <p className="mt-1 text-xl text-ink">
                  The computer says the {PART_WORDS[item.part]} is <strong>{item.value}</strong>
                </p>
                {record.isError && <p className="mt-2 text-sm text-red-300">{record.error.message}</p>}
                {canDecide ? (
                  picking ? (
                    <div className="mt-4">
                      <p className="mb-2 text-sm text-body">What is it really?</p>
                      <div className="flex flex-wrap gap-2">
                        {PICKABLE.filter((c) => c !== item.value).map((c) => (
                          <button
                            key={c}
                            type="button"
                            disabled={record.isPending}
                            onClick={() => answer('wrong', c)}
                            className="rounded-full border border-line-strong px-3 py-1 text-sm text-body hover:bg-raised disabled:opacity-50"
                          >
                            {c}
                          </button>
                        ))}
                      </div>
                      <button type="button" onClick={() => setPicking(false)} className="mt-3 text-sm text-brand-400 hover:underline">
                        Back
                      </button>
                    </div>
                  ) : (
                    <div className="mt-4 flex flex-wrap gap-2">
                      <button type="button" disabled={record.isPending} onClick={() => answer('right')}
                        className="rounded-md bg-emerald-700 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-600 disabled:opacity-50">
                        Right
                      </button>
                      <button type="button" disabled={record.isPending} onClick={() => setPicking(true)}
                        className="rounded-md border border-line-strong px-4 py-2 text-sm font-medium text-body hover:bg-raised disabled:opacity-50">
                        Wrong
                      </button>
                      <button type="button" disabled={record.isPending} onClick={() => answer('unclear')}
                        className="rounded-md px-4 py-2 text-sm text-muted hover:bg-raised disabled:opacity-50">
                        Can&rsquo;t tell
                      </button>
                    </div>
                  )
                ) : (
                  <p className="mt-4 text-sm text-muted">You can look, but only an investigator can check.</p>
                )}
              </div>
            </div>
          )}
        </div>
        {summary.data && <Summary s={summary.data} />}
      </div>
    </div>
  )
}
