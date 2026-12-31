import { api } from '../../common/api.ts'
import type { CurrentUser, SignInInput } from './models.ts'

export const AccountService = {
  me: () => api.get<CurrentUser>('/auth/me'),
  // The server sends the CSRF cookie first, then accepts the sign-in.
  signIn: async (input: SignInInput) => {
    await api.get('/auth/csrf')
    return api.post<CurrentUser>('/auth/sign-in', input)
  },
  signOut: () => api.post<void>('/auth/sign-out'),
}
