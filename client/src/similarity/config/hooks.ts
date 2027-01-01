import { useQuery } from '@tanstack/react-query'
import { SimilarityService } from './services.ts'

export const useSimilarCases = (caseId: string, enabled = true) =>
  useQuery({ queryKey: ['similar', caseId], queryFn: () => SimilarityService.get(caseId), enabled })
