import { api } from '../../common/api.ts'
import type { Graph } from './models.ts'

export const GraphService = {
  get: (caseId: string) => api.get<Graph>(`/cases/${caseId}/graph`),
}
