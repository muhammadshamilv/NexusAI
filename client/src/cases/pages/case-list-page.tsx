import { Plus } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { useMe } from '../../accounts/config/hooks.ts'
import { can } from '../../accounts/config/utils.ts'
import { useHomeDashboard } from '../../dashboard/config/hooks.ts'
import { HomeSummary } from '../../dashboard/pages/home-summary.tsx'
import { useCases } from '../config/hooks.ts'
import { categoryLabel, formatDateTime } from '../config/utils.ts'
import { StatusBadge } from './status-badge.tsx'

export function CaseListPage() {
  const me = useMe()
  const [showArchived, setShowArchived] = useState(false)
  const cases = useCases(showArchived)
  const navigate = useNavigate()
  const home = useHomeDashboard(!showArchived)
  const numbers = new Map(home.data?.by_case.map((r) => [r.id, r]))

  return (
    <div>
      <div className="mb-6 flex items-center justify-between">
        <h1 className="text-2xl font-semibold">{showArchived ? 'Archived cases' : 'Cases'}</h1>
        {can(me.data?.permissions, 'case.create') && (
          <Link
            to="/cases/new"
            className="flex items-center gap-1.5 rounded-md bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700"
          >
            <Plus className="size-4" aria-hidden />
            New case
          </Link>
        )}
      </div>

      <div className="mb-4 flex gap-1 text-sm">
        {[false, true].map((archived) => (
          <button
            key={String(archived)}
            type="button"
            onClick={() => setShowArchived(archived)}
            className={`rounded-md px-3 py-1.5 ${showArchived === archived ? 'bg-raised text-ink' : 'text-muted hover:text-ink'}`}
          >
            {archived ? 'Archived' : 'Active'}
          </button>
        ))}
      </div>

      {!showArchived && <HomeSummary />}

      {cases.isPending && <p className="text-muted">Loading cases…</p>}
      {cases.isError && (
        <p role="alert" className="rounded-md bg-red-950 px-3 py-2 text-sm text-red-200">
          {cases.error.message}
        </p>
      )}
      {cases.data && cases.data.length === 0 && (
        <div className="rounded-xl border border-dashed border-line-strong bg-panel p-10 text-center text-muted">
          {showArchived
            ? 'No archived cases.'
            : `You are not a member of any case yet.${can(me.data?.permissions, 'case.create') ? ' Create one to start adding evidence.' : ''}`}
        </div>
      )}
      {cases.data && cases.data.length > 0 && (
        <div className="overflow-hidden rounded-xl border border-line bg-panel">
          <table className="w-full text-left text-sm">
            <thead className="bg-page text-xs uppercase tracking-wide text-muted">
              <tr>
                <th className="px-4 py-3">Reference</th>
                <th className="px-4 py-3">Title</th>
                <th className="px-4 py-3">Category</th>
                <th className="px-4 py-3">Scene</th>
                <th className="px-4 py-3">Incident</th>
                <th className="px-4 py-3">Evidence</th>
                <th className="px-4 py-3">Waiting</th>
                <th className="px-4 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {cases.data.map((item) => (
                <tr
                  key={item.id}
                  tabIndex={0}
                  className="cursor-pointer hover:bg-raised focus:bg-raised focus:outline-none"
                  onClick={() => navigate(`/cases/${item.id}`)}
                  onKeyDown={(event) => event.key === 'Enter' && navigate(`/cases/${item.id}`)}
                >
                  <td className="px-4 py-3 font-mono text-body">{item.reference}</td>
                  <td className="px-4 py-3 font-medium text-ink">{item.title}</td>
                  <td className="px-4 py-3">{categoryLabel(item.category)}</td>
                  <td className="px-4 py-3 text-body">{item.scene_name}</td>
                  <td className="px-4 py-3 text-body">{formatDateTime(item.incident_start)}</td>
                  <td className="px-4 py-3 text-body">{numbers.get(item.id)?.evidence ?? ''}</td>
                  <td className="px-4 py-3 text-body">
                    {numbers.get(item.id)?.waiting ?? ''}
                    {(numbers.get(item.id)?.failed ?? 0) > 0 && <span className="ml-2 text-red-300">{numbers.get(item.id)?.failed} failed</span>}
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge status={item.status} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
