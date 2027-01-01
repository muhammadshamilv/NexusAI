import { api } from '../../common/api.ts'
import type { Dashboard, HomeDashboard } from './models.ts'

export const DashboardService = {
  home: () => api.get<HomeDashboard>('/dashboard'),
  get: (caseId: string) => api.get<Dashboard>(`/cases/${caseId}/dashboard`),
}
