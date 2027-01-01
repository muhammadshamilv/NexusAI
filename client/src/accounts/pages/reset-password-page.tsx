import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { Link } from 'react-router'
import { useResetPassword } from '../config/hooks.ts'
import { resetSchema, type ResetInput } from '../config/models.ts'
import { AuthCard, Field, inputClass } from './auth-card.tsx'

export function ResetPasswordPage() {
  const reset = useResetPassword()
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<ResetInput>({ resolver: zodResolver(resetSchema) })

  if (reset.isSuccess) {
    return (
      <AuthCard title="Password changed" intro="You were signed out everywhere. Sign in with your new password.">
        <Link to="/sign-in" className="block text-center text-sm font-medium text-brand-400 hover:underline">
          Go to sign in
        </Link>
      </AuthCard>
    )
  }

  return (
    <AuthCard title="Choose a new password" intro="Ask an administrator to allow a reset. They give you a one-time code that works for 30 minutes.">
      <form noValidate className="space-y-4" onSubmit={handleSubmit((values) => reset.mutate(values))}>
        <Field id="email" label="Email" error={errors.email}>
          <input id="email" type="email" autoComplete="username" className={inputClass} {...register('email')} />
        </Field>
        <Field id="code" label="One-time code" error={errors.code}>
          <input id="code" autoComplete="off" className={`${inputClass} font-mono`} {...register('code')} />
        </Field>
        <Field id="password" label="New password (10 or more characters)" error={errors.password}>
          <input id="password" type="password" autoComplete="new-password" className={inputClass} {...register('password')} />
        </Field>
        <Field id="again" label="Type it again" error={errors.again}>
          <input id="again" type="password" autoComplete="new-password" className={inputClass} {...register('again')} />
        </Field>
        {reset.error && (
          <p role="alert" className="rounded-md bg-red-950 px-3 py-2 text-sm text-red-200">
            {reset.error.message}
          </p>
        )}
        <button type="submit" disabled={reset.isPending} className="w-full rounded-md bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700 disabled:opacity-60">
          {reset.isPending ? 'Saving…' : 'Save new password'}
        </button>
        <Link to="/sign-in" className="block text-center text-sm text-muted hover:text-ink">
          Back to sign in
        </Link>
      </form>
    </AuthCard>
  )
}
