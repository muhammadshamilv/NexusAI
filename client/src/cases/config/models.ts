import { z } from 'zod'
import taxonomy from '../../../../shared/taxonomy.json'

// The one list of crime categories is shared/taxonomy.json. Nobody types the names again.
export const crimeCategories: string[] = taxonomy.crime_categories

export type CaseSummary = {
  id: string
  reference: string
  title: string
  category: string
  scene_name: string
  status: 'open' | 'closed'
  archived: boolean
  incident_start: string
}

export type CaseDetail = CaseSummary & {
  scene_latitude: number | null
  scene_longitude: number | null
  incident_end: string | null
  created_at: string
  updated_at: string
}

export type CreateCaseInput = {
  title: string
  category: string
  scene_name: string
  scene_latitude?: number | null
  scene_longitude?: number | null
  incident_start: string
  incident_end?: string | null
}

export type UpdateCaseInput = Partial<CreateCaseInput> & { status?: 'open' | 'closed' }

// The form keeps everything as text. utils.ts turns it into the payload.
const optionalNumber = (name: string, min: number, max: number) =>
  z
    .string()
    .trim()
    .refine((value) => value === '' || (!Number.isNaN(Number(value)) && Number(value) >= min && Number(value) <= max), {
      message: `${name} must be a number from ${min} to ${max}.`,
    })

export const createCaseSchema = z
  .object({
    title: z.string().trim().min(1, 'Enter a title.').max(150, 'Use 150 characters or fewer.'),
    category: z.string().min(1, 'Choose a category.'),
    scene_name: z.string().trim().min(1, 'Enter where it happened.').max(200),
    scene_latitude: optionalNumber('Latitude', -90, 90),
    scene_longitude: optionalNumber('Longitude', -180, 180),
    incident_start: z.string().min(1, 'Enter when the incident started.'),
    incident_end: z.string(),
  })
  .refine((value) => value.incident_end === '' || value.incident_end >= value.incident_start, {
    path: ['incident_end'],
    message: 'The incident cannot end before it starts.',
  })

export type CreateCaseForm = z.infer<typeof createCaseSchema>

export const emptyCaseForm: CreateCaseForm = {
  title: '',
  category: '',
  scene_name: '',
  scene_latitude: '',
  scene_longitude: '',
  incident_start: '',
  incident_end: '',
}

export type Member = { user_id: string; name: string; email: string; is_lead: boolean; role: string | null }
