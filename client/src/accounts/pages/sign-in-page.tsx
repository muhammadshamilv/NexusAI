import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { Link, Navigate, useNavigate } from 'react-router'
import { useMe, useSignIn } from '../config/hooks.ts'
import { can } from '../config/utils.ts'
import { signInSchema, type SignInInput } from '../config/models.ts'

export function SignInPage() {
  const me = useMe()
  const signIn = useSignIn()
  const navigate = useNavigate()
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<SignInInput>({ resolver: zodResolver(signInSchema) })

  const home = (user: { permissions: string[] }) => (can(user.permissions, 'case.view') ? '/cases' : '/users')
  if (me.data) return <Navigate to={home(me.data)} replace />

  return (
    <div className="flex min-h-screen items-center justify-center px-4">
      <div className="w-full max-w-sm rounded-xl border border-line bg-panel p-8 shadow-sm">
        <div className="mb-6 text-center">
          <h1 className="text-2xl font-semibold">NexusAI</h1>
          <p className="mt-1 text-sm text-muted">
            Investigation assistant. It describes evidence and never accuses anyone.
          </p>
        </div>

        <form
          noValidate
          className="space-y-4"
          onSubmit={handleSubmit((values) =>
            signIn.mutate(values, { onSuccess: (user) => navigate(home(user)) }),
          )}
        >
          <div>
            <label htmlFor="email" className="block text-sm font-medium text-body">
              Email
            </label>
            <input
              id="email"
              type="email"
              autoComplete="username"
              className="mt-1 w-full rounded-md border border-line-strong px-3 py-2 text-sm focus:border-brand-600 focus:outline-none focus:ring-1 focus:ring-brand-600"
              {...register('email')}
            />
            {errors.email && <p className="mt-1 text-sm text-red-300">{errors.email.message}</p>}
          </div>
          <div>
            <label htmlFor="password" className="block text-sm font-medium text-body">
              Password
            </label>
            <input
              id="password"
              type="password"
              autoComplete="current-password"
              className="mt-1 w-full rounded-md border border-line-strong px-3 py-2 text-sm focus:border-brand-600 focus:outline-none focus:ring-1 focus:ring-brand-600"
              {...register('password')}
            />
            {errors.password && <p className="mt-1 text-sm text-red-300">{errors.password.message}</p>}
          </div>

          {signIn.error && (
            <p role="alert" className="rounded-md bg-red-950 px-3 py-2 text-sm text-red-200">
              {signIn.error.message}
            </p>
          )}

          <button
            type="submit"
            disabled={signIn.isPending}
            className="w-full rounded-md bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700 disabled:opacity-60"
          >
            {signIn.isPending ? 'Signing in…' : 'Sign in'}
          </button>
          <Link to="/reset-password" className="block text-center text-sm text-muted hover:text-ink">
            Forgot your password?
          </Link>
        </form>
        <p className="mt-6 border-t border-line pt-4 text-center text-sm text-muted">
          New here?{' '}
          <Link to="/register" className="font-medium text-brand-400 hover:underline">
            Register
          </Link>
        </p>
      </div>
    </div>
  )
}
