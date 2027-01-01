export type NodeType = 'evidence' | 'description' | 'person' | 'vehicle' | 'object' | 'place'
export type EdgeKind = 'described' | 'wearing' | 'seen_on' | 'carrying' | 'near' | 'supports'
export type EdgeState = 'read' | 'suggested' | 'confirmed'

export type GraphNode = { id: string; type: NodeType; label: string; kind?: string; evidence_id?: string; observation_id?: string }
export type GraphEdge = {
  id: string
  kind: EdgeKind
  source: string
  target: string
  state: EdgeState
  evidence_id: string
  link_id?: string
  strength?: 'strong' | 'moderate' | 'weak'
  needs_review?: boolean
  reasons?: string[]
}
export type Graph = { nodes: GraphNode[]; edges: GraphEdge[]; left_out: number }
