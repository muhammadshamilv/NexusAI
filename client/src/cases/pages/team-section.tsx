import { useState } from 'react'
import { useAddMember, useMembers, useRemoveMember } from '../config/hooks.ts'

export function TeamSection({ caseId, canManage, closed, myId }: { caseId: string; canManage: boolean; closed: boolean; myId?: string }) {
  const members = useMembers(caseId)
  const add = useAddMember(caseId)
  const remove = useRemoveMember(caseId)
  const [email, setEmail] = useState('')
  const [lead, setLead] = useState(false)
  const error = add.error ?? remove.error

  return (
    <section className="mb-8 max-w-3xl rounded-xl border border-line bg-panel p-4">
      <h3 className="text-sm font-medium text-ink">Team on this case</h3>
      <p className="mt-1 text-sm text-muted">Everyone listed sees this case. Their role decides what they can do.</p>
      {members.isPending && <p className="mt-3 text-muted">Loading…</p>}
      {members.isError && <p className="mt-3 text-red-300">{members.error.message}</p>}
      {members.data && (
        <ul className="mt-3 divide-y divide-line">
          {members.data.map((m) => (
            <li key={m.user_id} className="flex flex-wrap items-center justify-between gap-2 py-2 text-sm">
              <span>
                <span className="font-medium text-ink">{m.name}</span>
                {m.user_id === myId && <span className="text-muted"> (you)</span>}
                <span className="text-muted"> · {m.email}</span>
              </span>
              <span className="flex items-center gap-2">
                <span className="rounded-full border border-line px-2.5 py-0.5 text-xs text-body">{m.role ?? 'No role'}</span>
                {m.is_lead && <span className="rounded-full bg-brand-600/20 px-2.5 py-0.5 text-xs text-brand-400">Case lead</span>}
                {canManage && !closed && m.user_id !== myId && (
                  <button
                    type="button"
                    disabled={remove.isPending}
                    onClick={() => remove.mutate(m.user_id)}
                    className="rounded-md border border-line-strong px-2 py-0.5 text-xs text-body hover:bg-raised disabled:opacity-60"
                  >
                    Remove
                  </button>
                )}
              </span>
            </li>
          ))}
        </ul>
      )}
      {canManage && !closed && (
        <form
          className="mt-3 flex flex-wrap items-center gap-2"
          onSubmit={(e) => {
            e.preventDefault()
            add.mutate({ email: email.trim(), is_lead: lead }, { onSuccess: () => { setEmail(''); setLead(false) } })
          }}
        >
          <input
            aria-label="Email of the person to add"
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="Their email, they need an approved account"
            className="min-w-64 flex-1 rounded-md border border-line-strong px-3 py-1.5 text-sm"
          />
          <label className="flex items-center gap-1.5 text-sm text-body">
            <input type="checkbox" checked={lead} onChange={(e) => setLead(e.target.checked)} /> Case lead
          </label>
          <button type="submit" disabled={add.isPending} className="rounded-md bg-brand-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-brand-700 disabled:opacity-60">
            Add to case
          </button>
        </form>
      )}
      {error && <p className="mt-2 text-sm text-red-300">{error.message}</p>}
    </section>
  )
}
