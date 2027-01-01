import { Check, Minus, X } from 'lucide-react'
import type { Reason } from '../config/models.ts'

export function ReasonLine({ reason }: { reason: Reason }) {
  const icon =
    reason.kind === 'support' ? (
      <Check className="mt-0.5 size-4 shrink-0 text-emerald-400" aria-label="Supports" />
    ) : reason.kind === 'conflict' ? (
      <X className="mt-0.5 size-4 shrink-0 text-red-400" aria-label="Does not match" />
    ) : (
      <Minus className="mt-0.5 size-4 shrink-0 text-muted" aria-label="Note" />
    )
  return (
    <li className="flex gap-2 text-sm">
      {icon}
      <span className={reason.kind === 'note' ? 'text-muted' : 'text-body'}>{reason.text}</span>
    </li>
  )
}
