import { useState } from 'react'
import { ApiError } from '../../common/api.ts'
import { formatDateTime } from '../../cases/config/utils.ts'
import { useActivate, useModelVersions, useRegister } from '../config/hooks.ts'
import type { FileState, ModelRow, VersionRow } from '../config/models.ts'

const STATE: Record<FileState, { text: string; style: string }> = {
  ok: { text: 'File matches', style: 'bg-emerald-950 text-emerald-300' },
  changed: { text: 'File changed', style: 'bg-red-950 text-red-300' },
  missing: { text: 'File missing', style: 'bg-red-950 text-red-300' },
  no_file: { text: 'No file', style: 'bg-slate-800 text-slate-300' },
  not_registered: { text: 'Not registered', style: 'bg-amber-950 text-amber-300' },
}
const button = 'rounded-md border border-line-strong px-3 py-1.5 text-sm font-medium text-body hover:bg-raised disabled:opacity-60'

// A change that the server wants confirmed answers 409 with the reason. The person confirms, then the same call is sent again.
type Ask = { text: string; go: () => void }

function Model({ m, ask, busy }: { m: ModelRow; ask: (run: (confirm: boolean) => Promise<unknown>) => void; busy: boolean }) {
  const activate = useActivate()
  const state = STATE[m.state]
  const a = m.active
  return (
    <li className="rounded-lg border border-line bg-panel p-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="font-medium text-ink">
            {m.code} · {m.name}
          </p>
          <p className="text-sm text-muted">{m.job}</p>
        </div>
        <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${state.style}`}>{state.text}</span>
      </div>

      {a ? (
        <>
          <p className="mt-3 text-sm text-body">
            <span className="text-muted">Active: </span>
            <span className="font-mono">{a.version}</span>
          </p>
          {a.file && (
            <p className="text-xs text-muted">
              {a.file} · hash {a.hash} · registered {formatDateTime(a.registered_at)}
            </p>
          )}
          <dl className="mt-2 grid gap-x-4 gap-y-1 text-sm sm:grid-cols-[auto_1fr]">
            {a.scores.map((s) => (
              <div key={s.label} className="contents">
                <dt className="text-muted">{s.label}</dt>
                <dd className="text-body">{s.value}</dd>
              </div>
            ))}
          </dl>
          <details className="mt-2">
            <summary className="cursor-pointer text-sm text-muted hover:text-body">Model card</summary>
            <p className="mt-1 text-sm text-body">{a.card}</p>
          </details>
        </>
      ) : (
        <p className="mt-3 text-sm text-muted">Nothing registered yet.</p>
      )}

      {m.needs_reprocess && <p className="mt-2 text-xs text-muted">A new version of this model means all evidence is processed again.</p>}

      {m.older.length > 0 && (
        <details className="mt-2">
          <summary className="cursor-pointer text-sm text-muted hover:text-body">Older versions ({m.older.length})</summary>
          <ul className="mt-1 space-y-1">
            {m.older.map((v: VersionRow) => (
              <li key={v.id} className="flex flex-wrap items-center justify-between gap-2 text-sm">
                <span className="font-mono text-body">
                  {v.version} <span className="font-sans text-xs text-muted">· {formatDateTime(v.registered_at)}</span>
                </span>
                <button type="button" disabled={busy || activate.isPending} onClick={() => ask((confirm) => activate.mutateAsync({ id: v.id, confirm }))} className={button}>
                  Make active
                </button>
              </li>
            ))}
          </ul>
        </details>
      )}
    </li>
  )
}

export function ModelVersionsPage() {
  const list = useModelVersions()
  const register = useRegister()
  const [asking, setAsking] = useState<Ask | null>(null)
  const [error, setError] = useState('')

  // Try without a confirm. If the server says it needs one, show its sentence and wait for the person.
  const ask = async (run: (confirm: boolean) => Promise<unknown>) => {
    setError('')
    setAsking(null)
    try {
      await run(false)
    } catch (e) {
      if (e instanceof ApiError && e.status === 409) {
        setAsking({
          text: e.message,
          go: () => {
            setAsking(null)
            run(true).catch((again: Error) => setError(again.message))
          },
        })
      } else {
        setError(e instanceof Error ? e.message : 'That did not work.')
      }
    }
  }

  if (list.isPending) return <p className="text-muted">Loading…</p>
  if (list.isError) return <p className="text-red-300">{list.error.message}</p>
  const { models, trace } = list.data
  const untraced = trace.observations - trace.traced

  return (
    <div className="mx-auto max-w-4xl">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-xl font-semibold text-ink">Model versions</h1>
        <button type="button" disabled={register.isPending} onClick={() => ask((confirm) => register.mutateAsync(confirm))} className="rounded-md bg-brand-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-brand-700 disabled:opacity-60">
          Register files on this computer
        </button>
      </div>
      <p className="mt-1 text-sm text-muted">
        {untraced === 0
          ? `All ${trace.observations} observations trace to the model versions that made them.`
          : `${untraced} of ${trace.observations} observations have no recorded model version (made before versions were recorded).`}
      </p>

      {asking && (
        <div className="mt-4 rounded-lg border border-amber-800 bg-amber-950/40 p-3 text-sm text-amber-100">
          <p>{asking.text}</p>
          <div className="mt-2 flex gap-2">
            <button type="button" onClick={asking.go} className="rounded-md bg-brand-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-brand-700">
              Confirm
            </button>
            <button type="button" onClick={() => setAsking(null)} className={button}>
              Cancel
            </button>
          </div>
        </div>
      )}
      {error && <p className="mt-3 text-sm text-red-300">{error}</p>}

      <ul className="mt-4 space-y-3">
        {models.map((m) => (
          <Model key={m.model} m={m} ask={ask} busy={register.isPending} />
        ))}
      </ul>
    </div>
  )
}
