import { Link } from 'react-router'
import { useSimilarCases } from '../config/hooks.ts'

export function SimilarCases({ caseId }: { caseId: string }) {
  const query = useSimilarCases(caseId)
  if (query.isPending || query.isError) return null // a missing permission or a slow answer must not break the Overview
  const { cases, label } = query.data
  return (
    <section className="mb-6 rounded-xl border border-line bg-panel p-4">
      <h3 className="text-sm font-medium text-ink">Similar cases</h3>
      {cases.length === 0 ? (
        <p className="mt-2 text-sm text-muted">No similar cases yet.</p>
      ) : (
        <>
          <p className="mt-1 text-xs text-muted">{label}. Out of 100.</p>
          <ul className="mt-3 divide-y divide-line">
            {cases.map((c) => (
              <li key={c.id} className="flex flex-wrap items-center gap-x-4 gap-y-1 py-2 text-sm">
                <span className="w-10 text-lg font-semibold text-ink">{c.score}</span>
                <span className="min-w-48 flex-1 text-body">
                  {c.member ? (
                    <Link to={`/cases/${c.id}`} className="text-brand-400 hover:underline">{c.reference} · {c.title}</Link>
                  ) : c.lead && c.lead.length > 0 ? (
                    <>Ask {c.lead.map((l) => `${l.name} (${l.email})`).join(', ')}</>
                  ) : (
                    'Lead investigator not known'
                  )}
                </span>
                <span className="flex flex-wrap gap-1.5">
                  {c.shared.map((s) => (
                    <span key={s} className="rounded-full border border-line px-2.5 py-0.5 text-xs text-body">{s}</span>
                  ))}
                </span>
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  )
}
