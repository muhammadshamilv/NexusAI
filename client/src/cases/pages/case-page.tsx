import { Archive, ArchiveRestore, ArrowLeft, LockKeyhole, Pencil, Unlock } from 'lucide-react'
import { useState } from 'react'
import { Link, useParams } from 'react-router'
import { useMe } from '../../accounts/config/hooks.ts'
import { can } from '../../accounts/config/utils.ts'
import { ApiError } from '../../common/api.ts'
import { useArchiveCase, useCase, useRestoreCase, useUpdateCase } from '../config/hooks.ts'
import { categoryLabel, formatDateTime } from '../config/utils.ts'
import { TeamSection } from './team-section.tsx'
import { Dashboard } from '../../dashboard/pages/overview-tab.tsx'
import { DescribePeopleTab } from '../../peoplelabel/pages/describe-people-tab.tsx'
import { CheckColoursTab } from '../../colourcheck/pages/check-colours-tab.tsx'
import { LinksTab, type LinkFilter } from '../../correlation/pages/links-tab.tsx'
import { FindingsTab } from '../../correlation/pages/findings-tab.tsx'
import { EvidenceTab } from '../../evidence/pages/evidence-tab.tsx'
import { SimilarCases } from '../../similarity/pages/similar-cases.tsx'
import { GraphTab } from '../../graph/pages/graph-tab.tsx'
import { TimelineTab } from '../../timeline/pages/timeline-tab.tsx'
import { StatusBadge } from './status-badge.tsx'

const TABS = ['Overview', 'Evidence', 'Links', 'Findings', 'Graph', 'Timeline', 'Check colours', 'Describe people'] as const

export function CasePage() {
  const { caseId = '' } = useParams()
  const me = useMe()
  const item = useCase(caseId)
  const update = useUpdateCase(caseId)
  const archive = useArchiveCase(caseId)
  const restore = useRestoreCase(caseId)
  const [confirmArchive, setConfirmArchive] = useState(false)
  const [tab, setTab] = useState<(typeof TABS)[number]>('Overview')
  const [linkFilter, setLinkFilter] = useState<LinkFilter>('all')

  if (item.isPending) return <p className="text-muted">Loading case…</p>
  if (item.isError) {
    const notFound = item.error instanceof ApiError && item.error.status === 404
    return (
      <div className="rounded-xl border border-line bg-panel p-10 text-center">
        <p className="text-ink">{notFound ? 'Case not found.' : item.error.message}</p>
        <Link to="/cases" className="mt-3 inline-block text-sm font-medium text-brand-400 hover:underline">
          Back to cases
        </Link>
      </div>
    )
  }

  const data = item.data
  const canManage = can(me.data?.permissions, 'case.manage')
  const archived = data.archived
  const closed = data.status === 'closed'
  const buttonClass =
    'flex items-center gap-1.5 rounded-md border border-line-strong bg-panel px-3 py-2 text-sm font-medium text-body hover:bg-raised disabled:opacity-60'

  return (
    <div>
      <Link to="/cases" className="mb-4 inline-flex items-center gap-1 text-sm text-muted hover:text-ink">
        <ArrowLeft className="size-4" aria-hidden /> Cases
      </Link>

      <div className="mb-6 flex items-start justify-between gap-4">
        <div>
          <p className="font-mono text-sm text-muted">{data.reference}</p>
          <h1 className="text-2xl font-semibold">{data.title}</h1>
          <div className="mt-2 flex items-center gap-3 text-sm text-body">
            <StatusBadge status={data.status} />
            <span>{categoryLabel(data.category)}</span>
          </div>
        </div>
        {canManage && (
          <div className="flex flex-wrap justify-end gap-2 print:hidden">
            {archived ? (
              <button type="button" disabled={restore.isPending} onClick={() => restore.mutate()} className={buttonClass}>
                <ArchiveRestore className="size-4" aria-hidden /> Restore case
              </button>
            ) : (
              <>
                {!closed && (
                  <Link to={`/cases/${caseId}/edit`} className={buttonClass}>
                    <Pencil className="size-4" aria-hidden /> Edit case
                  </Link>
                )}
                <button
                  type="button"
                  disabled={update.isPending}
                  onClick={() => update.mutate({ status: closed ? 'open' : 'closed' })}
                  className={buttonClass}
                >
                  {closed ? <Unlock className="size-4" aria-hidden /> : <LockKeyhole className="size-4" aria-hidden />}
                  {closed ? 'Reopen case' : 'Close case'}
                </button>
                <button type="button" onClick={() => setConfirmArchive(true)} className={buttonClass}>
                  <Archive className="size-4" aria-hidden /> Archive
                </button>
              </>
            )}
          </div>
        )}
      </div>

      {confirmArchive && !archived && (
        <div className="mb-4 rounded-md border border-line-strong bg-raised px-4 py-3 text-sm text-body">
          <p className="text-ink">Archive this case?</p>
          <p className="mt-1">
            It is hidden from the main list. Nothing is deleted, and you can restore it any time from the list of
            archived cases.
          </p>
          <div className="mt-3 flex gap-2">
            <button
              type="button"
              disabled={archive.isPending}
              onClick={() => archive.mutate(undefined, { onSuccess: () => setConfirmArchive(false) })}
              className="rounded-md bg-brand-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-brand-700 disabled:opacity-60"
            >
              {archive.isPending ? 'Archiving…' : 'Yes, archive it'}
            </button>
            <button type="button" onClick={() => setConfirmArchive(false)} className="px-3 py-1.5 text-sm text-body hover:text-ink">
              Cancel
            </button>
          </div>
        </div>
      )}

      {(update.error || archive.error || restore.error) && (
        <p role="alert" className="mb-4 rounded-md bg-red-950 px-3 py-2 text-sm text-red-200">
          {(update.error ?? archive.error ?? restore.error)?.message}
        </p>
      )}
      {archived && (
        <p className="mb-4 rounded-md bg-raised px-3 py-2 text-sm text-body">
          This case is archived. It is hidden from the main list and cannot be changed until it is restored.
        </p>
      )}
      {closed && !archived && (
        <p className="mb-4 rounded-md bg-raised px-3 py-2 text-sm text-body">
          This case is closed. You can read it, but not change it until it is reopened.
        </p>
      )}

      <div className="mb-6 flex gap-1 border-b border-line print:hidden">
        {TABS.map((name) => (
          <button
            key={name}
            type="button"
            onClick={() => { setLinkFilter('all'); setTab(name) }}
            className={`-mb-px border-b-2 px-4 py-2 text-sm font-medium ${
              tab === name
                ? 'border-brand-400 text-brand-300'
                : 'border-transparent text-muted hover:text-ink'
            }`}
          >
            {name}
          </button>
        ))}
      </div>

      {tab === 'Overview' && <Dashboard caseId={caseId} go={(t, filter) => { setLinkFilter(filter ?? 'all'); setTab(t) }} />}
      {tab === 'Overview' && <SimilarCases caseId={caseId} />}
      {tab === 'Overview' && <TeamSection caseId={caseId} canManage={canManage} closed={closed || archived} myId={me.data?.id} />}
      {tab === 'Overview' && (
        <dl className="grid max-w-2xl grid-cols-[10rem_1fr] gap-y-3 rounded-xl border border-line bg-panel p-6 text-sm">
          <dt className="text-muted">Scene</dt>
          <dd>{data.scene_name}</dd>
          <dt className="text-muted">Map position</dt>
          <dd>
            {data.scene_latitude !== null && data.scene_longitude !== null
              ? `${data.scene_latitude}, ${data.scene_longitude}`
              : 'Not set'}
          </dd>
          <dt className="text-muted">Incident started</dt>
          <dd>{formatDateTime(data.incident_start)}</dd>
          <dt className="text-muted">Incident ended</dt>
          <dd>{data.incident_end ? formatDateTime(data.incident_end) : 'Not set'}</dd>
          <dt className="text-muted">Created</dt>
          <dd>{formatDateTime(data.created_at)}</dd>
        </dl>
      )}
      {tab === 'Evidence' && (
        <EvidenceTab
          caseId={caseId}
          closed={closed || archived}
          canUpload={can(me.data?.permissions, 'evidence.upload')}
          canWithdraw={can(me.data?.permissions, 'evidence.withdraw')}
        />
      )}
      {tab === 'Links' && (
        <LinksTab key={linkFilter} initialFilter={linkFilter} caseId={caseId} canReview={can(me.data?.permissions, 'analysis.review')} canSearch={can(me.data?.permissions, 'analysis.search')} closed={closed || archived} />
      )}
      {tab === 'Findings' && <FindingsTab caseId={caseId} />}
      {tab === 'Describe people' && (
        <DescribePeopleTab caseId={caseId} canReview={can(me.data?.permissions, 'analysis.review')} closed={closed || archived} />
      )}
      {tab === 'Check colours' && (
        <CheckColoursTab caseId={caseId} canReview={can(me.data?.permissions, 'analysis.review')} closed={closed || archived} />
      )}
      {tab === 'Graph' && <GraphTab caseId={caseId} go={(t) => setTab(t)} />}
      {tab === 'Timeline' && (
        <TimelineTab caseId={caseId} incidentStart={data.incident_start} incidentEnd={data.incident_end} />
      )}
    </div>
  )
}
