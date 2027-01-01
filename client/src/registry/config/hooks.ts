import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { RegistryService } from './services.ts'

const KEY = ['model-versions']

export const useModelVersions = () => useQuery({ queryKey: KEY, queryFn: RegistryService.list })

function useChange<T>(fn: (input: T) => Promise<unknown>) {
  const queryClient = useQueryClient()
  return useMutation({ mutationFn: fn, onSuccess: () => queryClient.invalidateQueries({ queryKey: KEY }) })
}
export const useRegister = () => useChange((confirm: boolean) => RegistryService.register(confirm))
export const useActivate = () =>
  useChange(({ id, confirm }: { id: number; confirm: boolean }) => RegistryService.activate(id, confirm))
