import type { CreateCaseForm } from './models.ts'
import type { CreateCaseInput } from './models.ts'

export const caseKeys = {
  all: ['cases'] as const,
  detail: (id: string) => ['cases', id] as const,
}

// Times are shown in the business time zone, not the browser's.
const BUSINESS_ZONE = 'Asia/Kolkata'

export function formatDateTime(iso: string): string {
  return new Intl.DateTimeFormat('en-IN', {
    timeZone: BUSINESS_ZONE,
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(new Date(iso))
}

export function categoryLabel(category: string): string {
  const text = category.replaceAll('_', ' ')
  return text.charAt(0).toUpperCase() + text.slice(1)
}

// "2026-01-02T21:30" from the form means 21:30 in the business time zone (+05:30).
function toInstant(localValue: string): string {
  return `${localValue}:00+05:30`
}

export function toCreatePayload(form: CreateCaseForm): CreateCaseInput {
  return {
    title: form.title.trim(),
    category: form.category,
    scene_name: form.scene_name.trim(),
    scene_latitude: form.scene_latitude.trim() === '' ? null : Number(form.scene_latitude),
    scene_longitude: form.scene_longitude.trim() === '' ? null : Number(form.scene_longitude),
    incident_start: toInstant(form.incident_start),
    incident_end: form.incident_end === '' ? null : toInstant(form.incident_end),
  }
}
