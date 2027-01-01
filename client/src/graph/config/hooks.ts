import { useQuery } from '@tanstack/react-query'
import { GraphService } from './services.ts'

export const useGraph = (caseId: string) =>
  useQuery({ queryKey: ['graph', caseId], queryFn: () => GraphService.get(caseId), refetchInterval: 15000 })
