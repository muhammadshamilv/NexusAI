import { useState } from 'react'
import { Crop } from '../../colourcheck/pages/crop.tsx'
import { useLabelSummary, useNextPerson, useRecordLabel } from '../config/hooks.ts'
import { optionWords, QUESTIONS, type QuestionKey } from '../config/utils.ts'

type Answers = Partial<Record<QuestionKey, string>>

export function DescribePeopleTab({ caseId, canReview, closed }: { caseId: string; canReview: boolean; closed: boolean }) {
  const next = useNextPerson(caseId)
  const summary = useLabelSummary(caseId)
  const record = useRecordLabel(caseId)
  const item = next.data?.item ?? null
  const canDecide = canReview && !closed
  return (
    <div>
      <p className="mb-4 max-w-2xl text-sm text-muted">
        Describe each person you see, the way a witness would. Your answers are the right answers used to measure how well
        the computer reads clothes and finds a person from a sentence. They stay in this case and are never shared. Describe
        clothes and what they carry only, never a face or a name. Press &ldquo;can&rsquo;t tell&rdquo; when the picture is
        too small or dark.
      </p>
      <div className="grid gap-4 lg:grid-cols-[1fr_16rem]">
        <div className="rounded-xl border border-line bg-panel p-4">
          {next.isPending && <p className="text-muted">Finding one to describe…</p>}
          {next.isError && <p className="text-red-300">{next.error.message}</p>}
          {next.isSuccess && !item && <p className="text-muted">Nobody left to describe. Read more videos or pictures to add people.</p>}
          {item && (
            <Form
              key={item.observation.id}
              caseId={caseId}
              item={item}
              canDecide={canDecide}
              pending={record.isPending}
              error={record.isError ? record.error.message : null}
              onSave={(answers, sentence) =>
                record.mutate({
                  observation_id: item.observation.id,
                  upper_type: answers.upper_type!,
                  lower_type: answers.lower_type!,
                  carried: answers.carried!,
                  headwear: answers.headwear!,
                  sentence,
                })
              }
              onSkip={() => next.refetch()}
            />
          )}
        </div>
        {summary.data && (
          <aside className="rounded-xl border border-line bg-panel p-4 text-sm">
            <p className="text-xs font-medium uppercase tracking-wide text-muted">Described so far</p>
            <p className="mt-2 text-lg text-ink">{summary.data.described} people</p>
            <p className="text-body">{summary.data.with_sentence} with a sentence</p>
            <p className="mt-3 text-muted">Aim for about 40 people with a sentence. Fewer still gives a rough number.</p>
          </aside>
        )}
      </div>
    </div>
  )
}

function Form(props: {
  caseId: string
  item: NonNullable<ReturnType<typeof useNextPerson>['data']>['item'] & object
  canDecide: boolean
  pending: boolean
  error: string | null
  onSave: (a: Answers, sentence: string) => void
  onSkip: () => void
}) {
  const { item, canDecide, pending, error, onSave, onSkip } = props
  const [answers, setAnswers] = useState<Answers>({})
  const [sentence, setSentence] = useState('')
  const complete = QUESTIONS.every((q) => answers[q.key])
  return (
    <div className="grid gap-4 md:grid-cols-[auto_1fr]">
      <Crop caseId={props.caseId} o={item.observation} />
      <div>
        <p className="text-xs uppercase tracking-wide text-muted">{item.left} left to describe</p>
        {QUESTIONS.map((q) => (
          <fieldset key={q.key} className="mt-3">
            <legend className="mb-1 text-sm text-body">{q.title}</legend>
            <div className="flex flex-wrap gap-2">
              {q.options.map((o) => (
                <button
                  key={o}
                  type="button"
                  disabled={!canDecide}
                  onClick={() => setAnswers({ ...answers, [q.key]: o })}
                  className={`rounded-full border px-3 py-1 text-sm ${answers[q.key] === o ? 'border-emerald-500 bg-emerald-900/40 text-ink' : 'border-line-strong text-body hover:bg-raised'} disabled:opacity-50`}
                >
                  {optionWords(o)}
                </button>
              ))}
            </div>
          </fieldset>
        ))}
        <label className="mt-4 block text-sm text-body">
          Say it in one sentence, like a witness (optional)
          <input
            value={sentence}
            maxLength={300}
            disabled={!canDecide}
            onChange={(e) => setSentence(e.target.value)}
            placeholder="a man in a blue hoodie with a black backpack"
            className="mt-1 w-full rounded-md border border-line-strong bg-raised px-3 py-2 text-ink"
          />
        </label>
        {error && <p className="mt-2 text-sm text-red-300">{error}</p>}
        {canDecide ? (
          <div className="mt-4 flex gap-2">
            <button type="button" disabled={!complete || pending} onClick={() => onSave(answers, sentence)}
              className="rounded-md bg-emerald-700 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-600 disabled:opacity-50">
              Save
            </button>
            <button type="button" disabled={pending} onClick={onSkip} className="rounded-md px-4 py-2 text-sm text-muted hover:bg-raised disabled:opacity-50">
              Show another
            </button>
          </div>
        ) : (
          <p className="mt-4 text-sm text-muted">You can look, but only an investigator can describe.</p>
        )}
      </div>
    </div>
  )
}
