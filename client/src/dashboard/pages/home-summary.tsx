import { useHomeDashboard } from '../config/hooks.ts'

function Stat({ label, value, note, warn }: { label: string; value: number; note: string; warn?: boolean }) {
  return (
    <div className={`rounded-xl border p-4 ${warn ? 'border-red-400/40 bg-red-950/40' : 'border-line bg-panel'}`}>
      <p className="text-xs uppercase tracking-wide text-muted">{label}</p>
      <p className="mt-1 text-3xl font-semibold text-ink">{value}</p>
      <p className="mt-1 text-xs text-muted">{note}</p>
    </div>
  )
}

/** The same numbers as a case Overview, added up over every open case you are a member of. */
export function HomeSummary() {
  const home = useHomeDashboard()
  if (!home.data) return null
  const d = home.data
  return (
    <div className="mb-6 grid grid-cols-2 gap-3 md:grid-cols-5">
      <Stat label="Your cases" value={d.cases} note={`${d.open} open`} />
      <Stat label="Evidence" value={d.evidence} note="across your cases" />
      <Stat label="Waiting for you" value={d.waiting} note="links to accept or reject" />
      <Stat label="Accepted links" value={d.accepted} note="decided by a person" />
      <Stat label="Could not be read" value={d.failed} note={d.failed ? 'open the case to try again' : 'nothing is stuck'} warn={d.failed > 0} />
    </div>
  )
}
