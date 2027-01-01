import { useState } from 'react'
import { useApprove, useMe, useReject, useResetCode, useRoles, useUpdateUser, useUsers } from '../config/hooks.ts'
import type { RoleRow, UserRow } from '../config/models.ts'
import { formatDateTime } from '../../cases/config/utils.ts'

const STATUS_TEXT: Record<UserRow['status'], string> = {
  active: 'Active',
  disabled: 'Disabled',
  pending: 'Waiting',
  rejected: 'Rejected',
}
const button = 'rounded-md border border-line-strong px-3 py-1.5 text-sm font-medium text-body hover:bg-raised disabled:opacity-60'

function Waiting({ user, roles }: { user: UserRow; roles: RoleRow[] }) {
  const approve = useApprove()
  const reject = useReject()
  const asked = roles.find((r) => r.name === user.requested_role)
  const [roleId, setRoleId] = useState(asked?.id ?? '')
  const error = approve.error ?? reject.error
  return (
    <li className="rounded-lg border border-line bg-panel p-4">
      <p className="font-medium text-ink">{user.name}</p>
      <p className="text-sm text-muted">
        {user.email}
        {user.organisation && ` · ${user.organisation}`}
        {user.requested_role && ` · asked to be ${user.requested_role}`} · registered {formatDateTime(user.created_at)}
      </p>
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <select aria-label={`Role for ${user.name}`} value={roleId} onChange={(e) => setRoleId(e.target.value)} className="rounded-md border border-line-strong bg-panel px-2 py-1.5 text-sm">
          <option value="">Choose a role…</option>
          {roles.map((r) => (
            <option key={r.id} value={r.id}>
              {r.name}
            </option>
          ))}
        </select>
        <button type="button" disabled={!roleId || approve.isPending} onClick={() => approve.mutate({ id: user.id, roleId })} className="rounded-md bg-brand-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-brand-700 disabled:opacity-60">
          Approve
        </button>
        <button type="button" disabled={reject.isPending} onClick={() => reject.mutate(user.id)} className={button}>
          Reject
        </button>
      </div>
      {error && <p className="mt-2 text-sm text-red-300">{error.message}</p>}
    </li>
  )
}

function Account({ user, roles, mine }: { user: UserRow; roles: RoleRow[]; mine: boolean }) {
  const update = useUpdateUser()
  const reset = useResetCode()
  return (
    <li className="rounded-lg border border-line bg-panel p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="font-medium text-ink">
            {user.name} {mine && <span className="text-sm font-normal text-muted">(you)</span>}
          </p>
          <p className="text-sm text-muted">
            {user.email}
            {user.organisation && ` · ${user.organisation}`}
          </p>
        </div>
        <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${user.status === 'active' ? 'bg-emerald-950 text-emerald-300' : 'bg-slate-800 text-slate-300'}`}>
          {STATUS_TEXT[user.status]}
        </span>
      </div>
      {user.status !== 'rejected' && (
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <select
            aria-label={`Role of ${user.name}`}
            value={user.role_id ?? ''}
            disabled={mine || update.isPending}
            onChange={(e) => update.mutate({ id: user.id, role_id: e.target.value })}
            className="rounded-md border border-line-strong bg-panel px-2 py-1.5 text-sm"
          >
            {roles.map((r) => (
              <option key={r.id} value={r.id}>
                {r.name}
              </option>
            ))}
          </select>
          {!mine && (
            <button type="button" disabled={update.isPending} onClick={() => update.mutate({ id: user.id, status: user.status === 'active' ? 'disabled' : 'active' })} className={button}>
              {user.status === 'active' ? 'Disable' : 'Enable'}
            </button>
          )}
          {!mine && user.status === 'active' && (
            <button type="button" disabled={reset.isPending} onClick={() => reset.mutate(user.id)} className={button}>
              Allow password reset
            </button>
          )}
        </div>
      )}
      {reset.data && (
        <div className="mt-3 rounded-md border border-amber-400/40 bg-amber-950/40 p-3 text-sm text-amber-100">
          <p>
            One-time code: <strong className="font-mono text-lg">{reset.data.code}</strong>
          </p>
          <p className="mt-1">
            Give it to {user.name} yourself. It works once, for {reset.data.minutes} minutes, and cannot be shown again. They choose the new password at the
            &ldquo;Forgot your password?&rdquo; page, so you never learn it.
          </p>
        </div>
      )}
      {(update.error ?? reset.error) && <p className="mt-2 text-sm text-red-300">{(update.error ?? reset.error)?.message}</p>}
    </li>
  )
}

export function UsersPage() {
  const me = useMe()
  const users = useUsers()
  const roles = useRoles()
  if (users.isPending || roles.isPending) return <p className="text-muted">Loading accounts…</p>
  if (users.isError || roles.isError) return <p className="text-red-300">{(users.error ?? roles.error)?.message}</p>
  const waiting = users.data.filter((u) => u.status === 'pending')
  const others = users.data.filter((u) => u.status !== 'pending')

  return (
    <div className="max-w-3xl space-y-8">
      <div>
        <h1 className="text-2xl font-semibold">Accounts</h1>
        <p className="mt-1 text-sm text-muted">People register themselves and choose their own password. You approve them and give a role.</p>
      </div>
      <section>
        <h2 className="mb-3 text-sm font-medium uppercase tracking-wide text-muted">Waiting for approval ({waiting.length})</h2>
        {waiting.length === 0 ? <p className="text-sm text-muted">No registrations are waiting.</p> : <ul className="space-y-3">{waiting.map((u) => <Waiting key={u.id} user={u} roles={roles.data} />)}</ul>}
      </section>
      <section>
        <h2 className="mb-3 text-sm font-medium uppercase tracking-wide text-muted">Accounts ({others.length})</h2>
        <ul className="space-y-3">
          {others.map((u) => (
            <Account key={u.id} user={u} roles={roles.data} mine={u.id === me.data?.id} />
          ))}
        </ul>
      </section>
    </div>
  )
}
