export function StatusBadge({ status }: { status: 'open' | 'closed' }) {
  const style =
    status === 'open' ? 'bg-emerald-950 text-emerald-300 ring-emerald-400/30' : 'bg-raised text-body ring-slate-400/30'
  return (
    <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${style}`}>
      {status === 'open' ? 'Open' : 'Closed'}
    </span>
  )
}
