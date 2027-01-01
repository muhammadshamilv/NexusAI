import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ColourCheckService } from './services.ts'
import { checkKeys } from './utils.ts'

export const useNextCheck = (caseId: string) =>
  useQuery({ queryKey: checkKeys.next(caseId), queryFn: () => ColourCheckService.next(caseId), staleTime: 0, gcTime: 0 })

export const useCheckSummary = (caseId: string) =>
  useQuery({ queryKey: checkKeys.summary(caseId), queryFn: () => ColourCheckService.summary(caseId) })

export const useRecordCheck = (caseId: string) => {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (input: Parameters<typeof ColourCheckService.record>[1]) => ColourCheckService.record(caseId, input),
    onSuccess: (summary) => {
      queryClient.setQueryData(checkKeys.summary(caseId), summary)
      return queryClient.invalidateQueries({ queryKey: checkKeys.next(caseId) })
    },
  })
}
