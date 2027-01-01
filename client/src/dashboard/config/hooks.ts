import { useQuery } from '@tanstack/react-query'
import { DashboardService } from './services.ts'

export const useDashboard = (caseId: string) =>
  useQuery({ queryKey: ['dashboard', caseId], queryFn: () => DashboardService.get(caseId), refetchInterval: 15000 })

export const useHomeDashboard = (enabled = true) =>
  useQuery({ queryKey: ['dashboard', 'home'], queryFn: DashboardService.home, refetchInterval: 15000, enabled })
