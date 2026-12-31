import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import type { UpdateCaseInput } from './models.ts'
import { CaseService } from './services.ts'
import { caseKeys } from './utils.ts'

export const useCases = () => useQuery({ queryKey: caseKeys.all, queryFn: CaseService.list })

export const useCase = (id: string) =>
  useQuery({ queryKey: caseKeys.detail(id), queryFn: () => CaseService.get(id) })

export const useCreateCase = () => {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: CaseService.create,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: caseKeys.all }),
  })
}

export const useUpdateCase = (id: string) => {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (input: UpdateCaseInput) => CaseService.update(id, input),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: caseKeys.all }),
  })
}
