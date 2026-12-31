import { z } from 'zod'

export type CurrentUser = {
  id: string
  email: string
  name: string
  role: string | null
  permissions: string[]
}

// Quick messages while typing. The server's check is the one that decides.
export const signInSchema = z.object({
  email: z.string().trim().min(1, 'Enter your email address.').email('That is not an email address.'),
  password: z.string().min(1, 'Enter your password.'),
})

export type SignInInput = z.infer<typeof signInSchema>
