import { Navigate, useNavigate } from 'react-router'
import { useMe } from '../../accounts/config/hooks.ts'
import { can } from '../../accounts/config/utils.ts'
import { useCreateCase } from '../config/hooks.ts'
import { toCreatePayload } from '../config/utils.ts'
import { emptyCaseForm } from '../config/models.ts'
import { CaseForm } from './case-form.tsx'

export function CreateCasePage() {
  const me = useMe()
  const create = useCreateCase()
  const navigate = useNavigate()

  // The server refuses too. This only keeps the page honest.
  if (me.data && !can(me.data.permissions, 'case.create')) return <Navigate to="/cases" replace />

  return (
    <div className="mx-auto max-w-2xl">
      <h1 className="mb-6 text-2xl font-semibold">New case</h1>
      <CaseForm
        defaults={emptyCaseForm}
        submitLabel="Create case"
        pendingLabel="Creating…"
        pending={create.isPending}
        error={create.error?.message ?? null}
        cancelTo="/cases"
        onSubmit={(values) =>
          create.mutate(toCreatePayload(values), { onSuccess: (created) => navigate(`/cases/${created.id}`) })
        }
      />
    </div>
  )
}
