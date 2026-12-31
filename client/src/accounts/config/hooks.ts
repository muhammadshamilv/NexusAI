import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ApiError } from '../../common/api.ts'
import type { CurrentUser } from './models.ts'
import { AccountService } from './services.ts'
import { accountKeys } from './utils.ts'

// null means "not signed in". Any other failure is a real error.
export const useMe = () =>
  useQuery<CurrentUser | null>({
    queryKey: accountKeys.me,
    queryFn: async () => {
      try {
        return await AccountService.me()
      } catch (error) {
        if (error instanceof ApiError && (error.status === 401 || error.status === 403)) return null
        throw error
      }
    },
  })

export const useSignIn = () => {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: AccountService.signIn,
    onSuccess: (user) => {
      queryClient.clear()
      queryClient.setQueryData(accountKeys.me, user)
    },
  })
}

export const useSignOut = () => {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: AccountService.signOut,
    onSuccess: () => {
      queryClient.clear()
      queryClient.setQueryData(accountKeys.me, null)
    },
  })
}
