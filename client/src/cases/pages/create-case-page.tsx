import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { Link, Navigate, useNavigate } from 'react-router'
import { useMe } from '../../accounts/config/hooks.ts'
import { can } from '../../accounts/config/utils.ts'
import { useCreateCase } from '../config/hooks.ts'
import { createCaseSchema, crimeCategories, type CreateCaseForm } from '../config/models.ts'
import { categoryLabel, toCreatePayload } from '../config/utils.ts'

const inputClass =
  'mt-1 w-full rounded-md border border-line-strong px-3 py-2 text-sm focus:border-brand-600 focus:outline-none focus:ring-1 focus:ring-brand-600'

export function CreateCasePage() {
  const me = useMe()
  const create = useCreateCase()
  const navigate = useNavigate()
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<CreateCaseForm>({
    resolver: zodResolver(createCaseSchema),
    defaultValues: {
      title: '',
      category: '',
      scene_name: '',
      scene_latitude: '',
      scene_longitude: '',
      incident_start: '',
      incident_end: '',
    },
  })

  // The server refuses too. This only keeps the page honest.
  if (me.data && !can(me.data.permissions, 'case.create')) return <Navigate to="/cases" replace />

  return (
    <div className="mx-auto max-w-2xl">
      <h1 className="mb-6 text-2xl font-semibold">New case</h1>
      <form
        noValidate
        className="space-y-5 rounded-xl border border-line bg-panel p-6"
        onSubmit={handleSubmit((values) =>
          create.mutate(toCreatePayload(values), {
            onSuccess: (created) => navigate(`/cases/${created.id}`),
          }),
        )}
      >
        <div>
          <label htmlFor="title" className="block text-sm font-medium text-body">
            Title
          </label>
          <input id="title" className={inputClass} placeholder="Jewellery shop theft" {...register('title')} />
          {errors.title && <p className="mt-1 text-sm text-red-300">{errors.title.message}</p>}
        </div>

        <div>
          <label htmlFor="category" className="block text-sm font-medium text-body">
            Category
          </label>
          <select id="category" className={inputClass} {...register('category')}>
            <option value="">Choose…</option>
            {crimeCategories.map((category) => (
              <option key={category} value={category}>
                {categoryLabel(category)}
              </option>
            ))}
          </select>
          {errors.category && <p className="mt-1 text-sm text-red-300">{errors.category.message}</p>}
        </div>

        <div>
          <label htmlFor="scene_name" className="block text-sm font-medium text-body">
            Scene name
          </label>
          <input id="scene_name" className={inputClass} placeholder="Jewellery shop, Main Road" {...register('scene_name')} />
          {errors.scene_name && <p className="mt-1 text-sm text-red-300">{errors.scene_name.message}</p>}
        </div>

        <div className="grid grid-cols-2 gap-4">
          <div>
            <label htmlFor="scene_latitude" className="block text-sm font-medium text-body">
              Latitude <span className="font-normal text-muted">(optional)</span>
            </label>
            <input id="scene_latitude" inputMode="decimal" className={inputClass} {...register('scene_latitude')} />
            {errors.scene_latitude && <p className="mt-1 text-sm text-red-300">{errors.scene_latitude.message}</p>}
          </div>
          <div>
            <label htmlFor="scene_longitude" className="block text-sm font-medium text-body">
              Longitude <span className="font-normal text-muted">(optional)</span>
            </label>
            <input id="scene_longitude" inputMode="decimal" className={inputClass} {...register('scene_longitude')} />
            {errors.scene_longitude && <p className="mt-1 text-sm text-red-300">{errors.scene_longitude.message}</p>}
          </div>
        </div>

        <div className="grid grid-cols-2 gap-4">
          <div>
            <label htmlFor="incident_start" className="block text-sm font-medium text-body">
              Incident start
            </label>
            <input id="incident_start" type="datetime-local" className={inputClass} {...register('incident_start')} />
            {errors.incident_start && <p className="mt-1 text-sm text-red-300">{errors.incident_start.message}</p>}
          </div>
          <div>
            <label htmlFor="incident_end" className="block text-sm font-medium text-body">
              Incident end <span className="font-normal text-muted">(optional)</span>
            </label>
            <input id="incident_end" type="datetime-local" className={inputClass} {...register('incident_end')} />
            {errors.incident_end && <p className="mt-1 text-sm text-red-300">{errors.incident_end.message}</p>}
          </div>
        </div>
        <p className="text-xs text-muted">Times are in India time (IST). They can be approximate.</p>

        {create.error && (
          <p role="alert" className="rounded-md bg-red-950 px-3 py-2 text-sm text-red-200">
            {create.error.message}
          </p>
        )}

        <div className="flex items-center justify-end gap-3">
          <Link to="/cases" className="text-sm font-medium text-body hover:text-ink">
            Cancel
          </Link>
          <button
            type="submit"
            disabled={create.isPending}
            className="rounded-md bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700 disabled:opacity-60"
          >
            {create.isPending ? 'Creating…' : 'Create case'}
          </button>
        </div>
      </form>
    </div>
  )
}
