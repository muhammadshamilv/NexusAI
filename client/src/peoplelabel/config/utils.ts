export const labelKeys = {
  next: (caseId: string) => ['cases', caseId, 'people-labels', 'next'] as const,
  summary: (caseId: string) => ['cases', caseId, 'people-labels', 'summary'] as const,
}

// The same words as shared/taxonomy.json. "unknown" is shown as "can't tell".
export const QUESTIONS = [
  { key: 'upper_type', title: 'What is on top?', options: ['hoodie', 'jacket', 'shirt', 'other', 'unknown'] },
  { key: 'lower_type', title: 'What is on the legs?', options: ['trousers', 'shorts', 'skirt_or_dress', 'unknown'] },
  { key: 'headwear', title: 'Anything on the head?', options: ['helmet', 'hat', 'none', 'unknown'] },
  { key: 'carried', title: 'Carrying anything?', options: ['backpack', 'bag', 'none', 'unknown'] },
] as const

export type QuestionKey = (typeof QUESTIONS)[number]['key']

export function optionWords(option: string): string {
  if (option === 'unknown') return "can't tell"
  if (option === 'skirt_or_dress') return 'skirt or dress'
  return option
}
