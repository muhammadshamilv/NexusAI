import type { CaseDetail, CreateCaseForm, CreateCaseInput } from './models.ts'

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

// The other way: a saved time becomes the text the form shows, in the business time zone.
function toLocalValue(iso: string): string {
  const text = new Intl.DateTimeFormat('sv-SE', {
    timeZone: BUSINESS_ZONE,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }).format(new Date(iso))
  return text.replace(' ', 'T')
}

export function toFormValues(detail: CaseDetail): CreateCaseForm {
  return {
    title: detail.title,
    category: detail.category,
    scene_name: detail.scene_name,
    scene_latitude: detail.scene_latitude === null ? '' : String(detail.scene_latitude),
    scene_longitude: detail.scene_longitude === null ? '' : String(detail.scene_longitude),
    incident_start: toLocalValue(detail.incident_start),
    incident_end: detail.incident_end ? toLocalValue(detail.incident_end) : '',
  }
}
