import type { Observation } from '../../evidence/config/models.ts'

export type NextPerson = { observation: Observation; left: number }
export type LabelSummary = { described: number; with_sentence: number; can_tell: number }
export type LabelInput = {
  observation_id: string
  upper_type: string
  lower_type: string
  carried: string
  headwear: string
  sentence: string
}
