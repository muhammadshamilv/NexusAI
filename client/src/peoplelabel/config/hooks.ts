import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { PersonLabelService } from './services.ts'
import { labelKeys } from './utils.ts'

export const useNextPerson = (caseId: string) =>
  useQuery({ queryKey: labelKeys.next(caseId), queryFn: () => PersonLabelService.next(caseId), staleTime: 0, gcTime: 0 })

export const useLabelSummary = (caseId: string) =>
  useQuery({ queryKey: labelKeys.summary(caseId), queryFn: () => PersonLabelService.summary(caseId) })

export const useRecordLabel = (caseId: string) => {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (input: Parameters<typeof PersonLabelService.record>[1]) => PersonLabelService.record(caseId, input),
    onSuccess: (summary) => {
      queryClient.setQueryData(labelKeys.summary(caseId), summary)
      return queryClient.invalidateQueries({ queryKey: labelKeys.next(caseId) })
    },
  })
}
