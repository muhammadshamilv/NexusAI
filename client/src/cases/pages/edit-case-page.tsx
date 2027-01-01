import { Link, Navigate, useNavigate, useParams } from 'react-router'
import { useMe } from '../../accounts/config/hooks.ts'
import { can } from '../../accounts/config/utils.ts'
import { useCase, useUpdateCase } from '../config/hooks.ts'
import { toCreatePayload, toFormValues } from '../config/utils.ts'
import { CaseForm } from './case-form.tsx'

export function EditCasePage() {
  const { caseId = '' } = useParams()
  const me = useMe()
  const item = useCase(caseId)
  const update = useUpdateCase(caseId)
  const navigate = useNavigate()
  const back = `/cases/${caseId}`

  if (me.data && !can(me.data.permissions, 'case.manage')) return <Navigate to={back} replace />
  if (item.isPending) return <p className="text-muted">Loading case…</p>
  if (item.isError) return <p className="text-red-300">{item.error.message}</p>

  if (item.data.archived || item.data.status === 'closed') {
    return (
      <div className="mx-auto max-w-2xl rounded-xl border border-line bg-panel p-8 text-center">
        <p className="text-ink">
          {item.data.archived
            ? 'This case is archived. Restore it before editing.'
            : 'This case is closed. Reopen it before editing.'}
        </p>
        <Link to={back} className="mt-3 inline-block text-sm font-medium text-brand-400 hover:underline">
          Back to the case
        </Link>
      </div>
    )
  }

  return (
    <div className="mx-auto max-w-2xl">
      <p className="font-mono text-sm text-muted">{item.data.reference}</p>
      <h1 className="mb-6 text-2xl font-semibold">Edit case</h1>
      <CaseForm
        defaults={toFormValues(item.data)}
        submitLabel="Save changes"
        pendingLabel="Saving…"
        pending={update.isPending}
        error={update.error?.message ?? null}
        cancelTo={back}
        onSubmit={(values) => update.mutate(toCreatePayload(values), { onSuccess: () => navigate(back) })}
      />
    </div>
  )
}
