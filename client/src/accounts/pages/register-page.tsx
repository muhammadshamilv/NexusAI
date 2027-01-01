import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { Link } from 'react-router'
import { useRequestAccess } from '../config/hooks.ts'
import { requestAccessSchema, type RequestAccessInput } from '../config/models.ts'
import { AuthCard, Field, inputClass } from './auth-card.tsx'

export function RegisterPage() {
  const ask = useRequestAccess()
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<RequestAccessInput>({ resolver: zodResolver(requestAccessSchema), defaultValues: { requested_role: 'Investigator' } })

  if (ask.isSuccess) {
    return (
      <AuthCard title="Registration submitted" intro={ask.data.detail}>
        <Link to="/sign-in" className="block text-center text-sm font-medium text-brand-400 hover:underline">
          Back to sign in
        </Link>
      </AuthCard>
    )
  }

  return (
    <AuthCard title="Register" intro="An administrator approves each registration. You choose your own password, and no administrator ever sees it.">
      <form noValidate className="space-y-4" onSubmit={handleSubmit((values) => ask.mutate(values))}>
        <Field id="name" label="Your name" error={errors.name}>
          <input id="name" autoComplete="name" className={inputClass} {...register('name')} />
        </Field>
        <Field id="email" label="Email" error={errors.email}>
          <input id="email" type="email" autoComplete="username" className={inputClass} {...register('email')} />
        </Field>
        <Field id="organisation" label="Organisation (optional)" error={errors.organisation}>
          <input id="organisation" className={inputClass} {...register('organisation')} />
        </Field>
        <Field id="requested_role" label="Role you are asking for" error={errors.requested_role}>
          <select id="requested_role" defaultValue="Investigator" className={inputClass} {...register('requested_role')}>
            <option value="Lead Investigator">Lead Investigator: creates and runs cases</option>
            <option value="Investigator">Investigator: adds evidence and reviews links</option>
            <option value="Viewer">Viewer: can only look and search</option>
          </select>
          <p className="mt-1 text-xs text-muted">The administrator decides the final role.</p>
        </Field>
        <Field id="password" label="Choose a password (10 or more characters)" error={errors.password}>
          <input id="password" type="password" autoComplete="new-password" className={inputClass} {...register('password')} />
        </Field>
        <Field id="again" label="Type the password again" error={errors.again}>
          <input id="again" type="password" autoComplete="new-password" className={inputClass} {...register('again')} />
        </Field>
        {ask.error && (
          <p role="alert" className="rounded-md bg-red-950 px-3 py-2 text-sm text-red-200">
            {ask.error.message}
          </p>
        )}
        <button type="submit" disabled={ask.isPending} className="w-full rounded-md bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700 disabled:opacity-60">
          {ask.isPending ? 'Submitting…' : 'Register'}
        </button>
        <Link to="/sign-in" className="block text-center text-sm text-muted hover:text-ink">
          I already have an account
        </Link>
      </form>
    </AuthCard>
  )
}
