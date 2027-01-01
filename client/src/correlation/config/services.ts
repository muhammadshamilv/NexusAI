import { api } from '../../common/api.ts'
import type { Decision, Link } from './models.ts'

export const LinkService = {
  list: (caseId: string) => api.get<Link[]>(`/cases/${caseId}/links`),
  refresh: (caseId: string) => api.post<Link[]>(`/cases/${caseId}/links/refresh`),
  review: (caseId: string, linkId: string, decision: Decision) =>
    api.post<Link>(`/cases/${caseId}/links/${linkId}/review`, { decision }),
}
