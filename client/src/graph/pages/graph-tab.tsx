import { useState } from 'react'
import { useGraph } from '../config/hooks.ts'
import type { EdgeKind, Graph, GraphEdge, GraphNode } from '../config/models.ts'

const COLUMNS = ['Said by', 'What was said', 'People', 'Clothes', 'Vehicles and bags', 'Video or photo', 'Camera']
const ROW = 46
const COL_W = 190
const NODE_W = 160
const NODE_H = 30
const TEXT_KINDS = ['statement', 'report', 'note', 'vehicle_info']

const column = (n: GraphNode): number => {
  if (n.type === 'evidence') return TEXT_KINDS.includes(n.kind ?? '') ? 0 : 5
  if (n.type === 'place') return 6
  if (n.type === 'description') return n.id.startsWith('d:') ? 3 : 1
  return n.type === 'person' ? 2 : 4
}
const SAYS: Record<EdgeKind, string> = {
  described: 'described', wearing: 'wearing', seen_on: 'seen on', carrying: 'carrying', near: 'filmed at', supports: 'may be the same',
}
const short = (s: string) => (s.length > 24 ? `${s.slice(0, 23)}…` : s)
const STYLE = {
  confirmed: { stroke: '#34d399', width: 3, dash: undefined },
  suggested: { stroke: '#fbbf24', width: 2.5, dash: '6 5' },
  read: { stroke: '#64748b', width: 1.3, dash: undefined },
} as const

function layout(graph: Graph) {
  const rows = COLUMNS.map(() => 0)
  const at = new Map<string, { x: number; y: number }>()
  for (const n of graph.nodes) {
    const c = column(n)
    at.set(n.id, { x: c * COL_W + 10, y: 36 + rows[c]++ * ROW })
  }
  return { at, height: 36 + Math.max(1, ...rows) * ROW }
}

export function GraphTab({ caseId, go }: { caseId: string; go: (tab: 'Evidence' | 'Links') => void }) {
  const query = useGraph(caseId)
  const [onlyAccepted, setOnlyAccepted] = useState(false)
  const [strongOnly, setStrongOnly] = useState(false)
  const [clothes, setClothes] = useState(true)
  const [picked, setPicked] = useState<string | null>(null)
  // The path the investigator is following: each box clicked after the first must be joined to the one before it.
  const [path, setPath] = useState<string[]>([])

  if (query.isPending) return <p className="text-muted">Loading the graph…</p>
  if (query.isError) return <p className="text-red-300">{query.error.message}</p>
  const graph = query.data
  if (graph.nodes.length === 0) return <p className="text-muted">Nothing to draw yet. Add evidence and wait until it has been read.</p>

  const shown = clothes ? graph.nodes : graph.nodes.filter((n) => column(n) !== 3)
  const ids = new Set(shown.map((n) => n.id))
  const { at, height } = layout({ ...graph, nodes: shown })
  const edges = graph.edges.filter(
    (e) => ids.has(e.source) && ids.has(e.target) && (e.kind !== 'supports' || ((!onlyAccepted || e.state === 'confirmed') && (!strongOnly || e.strength === 'strong'))),
  )
  const label = (id: string) => graph.nodes.find((n) => n.id === id)?.label ?? ''
  const chosen = edges.find((e) => e.id === picked)
  const last = path[path.length - 1]
  const joined = (a: string, b: string) => edges.some((e) => (e.source === a && e.target === b) || (e.source === b && e.target === a))
  const onPath = (e: GraphEdge) => path.some((id, i) => i > 0 && ((e.source === path[i - 1] && e.target === id) || (e.target === path[i - 1] && e.source === id)))
  const options = new Set(last ? edges.filter((e) => e.source === last || e.target === last).map((e) => (e.source === last ? e.target : e.source)) : [])
  const pick = (id: string) => {
    const at = path.indexOf(id)
    if (at >= 0 && at === path.length - 1) setPath(path.slice(0, -1)) // click the last box again: one step back
    else if (at >= 0) setPath(path.slice(0, at + 1)) // click an earlier box: go back to it
    else setPath(last && joined(last, id) ? [...path, id] : [id]) // a box joined to the last one extends the path, any other starts a new one
    setPicked(null)
  }
  // Nothing chosen: accepted links stand out. A path chosen: the path is bright, the next possible steps are medium, the rest is faint.
  const strength = (e: GraphEdge) =>
    path.length === 0 ? (e.state === 'confirmed' ? 1 : 0.2) : onPath(e) ? 1 : e.source === last || e.target === last ? 0.55 : 0.05
  const toggle = 'rounded-md border px-2.5 py-1 text-sm'
  const on = 'border-brand-400 bg-raised text-ink'
  const off = 'border-line-strong text-body hover:bg-raised'

  return (
    <div>
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <button type="button" className={`${toggle} ${onlyAccepted ? on : off}`} onClick={() => setOnlyAccepted(!onlyAccepted)}>
          Accepted links only
        </button>
        <button type="button" className={`${toggle} ${strongOnly ? on : off}`} onClick={() => setStrongOnly(!strongOnly)}>
          Strong links only
        </button>
        <button type="button" className={`${toggle} ${clothes ? on : off}`} onClick={() => setClothes(!clothes)}>
          Clothes and colours
        </button>
        <span className="ml-auto flex items-center gap-4 text-xs text-muted">
          <span><b className="text-emerald-400">━</b> accepted</span>
          <span><b className="text-amber-400">╍</b> suggested</span>
          <span><b className="text-slate-500">─</b> read from evidence</span>
        </span>
      </div>
      {path.length > 0 && (
        <p className="mb-2 flex flex-wrap items-center gap-2 text-sm text-body">
          <span className="text-muted">Path:</span> {path.map((id) => label(id)).join('  →  ')}
          <button type="button" className="text-muted hover:text-ink" onClick={() => setPath([])}>Clear</button>
        </p>
      )}
      {graph.left_out > 0 && <p className="mb-2 text-sm text-muted">{graph.left_out} less important items are not drawn.</p>}
      <div className="max-h-[70vh] overflow-auto rounded-xl border border-line bg-panel">
        <svg width={COLUMNS.length * COL_W + 20} height={height} role="img" aria-label="Graph of connections in this case">
          {COLUMNS.map((name, i) => (i === 3 && !clothes ? null : (
            <text key={name} x={i * COL_W + 10} y={16} className="fill-slate-500 text-[11px]">{name}</text>
          )))}
          {edges.map((e) => {
            const a = at.get(e.source), b = at.get(e.target)
            if (!a || !b) return null
            const forward = a.x <= b.x
            const x1 = forward ? a.x + NODE_W : a.x, x2 = forward ? b.x : b.x + NODE_W
            const y1 = a.y + NODE_H / 2, y2 = b.y + NODE_H / 2
            const mid = (x1 + x2) / 2
            const d = `M${x1},${y1} C${mid},${y1} ${mid},${y2} ${x2},${y2}`
            const s = STYLE[e.state]
            return (
              <g key={e.id} opacity={strength(e)}>
                <path d={d} fill="none" stroke={s.stroke} strokeWidth={e.id === picked || onPath(e) ? s.width + 2 : s.width} strokeDasharray={s.dash} />
                <path
                  d={d} fill="none" stroke="transparent" strokeWidth={12} className="cursor-pointer"
                  onClick={() => setPicked(e.id === picked ? null : e.id)}
                >
                  <title>{`${label(e.source)} ${SAYS[e.kind]} ${label(e.target)}`}</title>
                </path>
              </g>
            )
          })}
          {shown.map((n) => {
            const p = at.get(n.id)!
            return (
              <g key={n.id} transform={`translate(${p.x},${p.y})`} className="cursor-pointer" onClick={() => pick(n.id)}>
                <rect width={NODE_W} height={NODE_H} rx={6} className={path.includes(n.id) ? 'fill-raised stroke-brand-400' : options.has(n.id) ? 'fill-slate-900 stroke-slate-300' : 'fill-slate-900 stroke-slate-600'} strokeWidth={path.includes(n.id) ? 2.5 : 1} strokeDasharray={!path.includes(n.id) && options.has(n.id) ? '4 3' : undefined} opacity={path.length === 0 || path.includes(n.id) || options.has(n.id) ? 1 : 0.45} />
                <text x={8} y={19} className="fill-slate-200 text-[12px]">{short(n.label)}<title>{n.label}</title></text>
              </g>
            )
          })}
        </svg>
      </div>
      {chosen ? (
        <div className="mt-3 rounded-xl border border-line bg-panel p-4 text-sm">
          <p className="text-ink">
            <b>{label(chosen.source)}</b> <span className="text-muted">{SAYS[chosen.kind]}</span> <b>{label(chosen.target)}</b>
          </p>
          <p className="mt-1 text-muted">
            {chosen.state === 'confirmed' && 'You accepted this link.'}
            {chosen.state === 'suggested' && 'A suggestion from the computer. Nobody has decided yet.'}
            {chosen.state === 'read' && 'Read from the evidence by the computer.'}
            {chosen.strength && ` Strength: ${chosen.strength}.`}
          </p>
          {chosen.reasons && chosen.reasons.length > 0 && (
            <ul className="mt-2 list-disc pl-5 text-body">{chosen.reasons.map((r) => <li key={r}>{r}</li>)}</ul>
          )}
          <div className="mt-3 flex gap-2">
            <button type="button" className={`${toggle} ${off}`} onClick={() => go('Evidence')}>Open evidence</button>
            {chosen.link_id && <button type="button" className={`${toggle} ${off}`} onClick={() => go('Links')}>Open in Links</button>}
          </div>
        </div>
      ) : (
        <p className="mt-3 text-sm text-muted">Click a box to start following a path. Click the next box to go further. Click a line to see why it is there.</p>
      )}
    </div>
  )
}
