import type { Observation } from '../../evidence/config/models.ts'

export type Part = 'upper_colour' | 'lower_colour' | 'colour'
export type Verdict = 'right' | 'wrong' | 'unclear'

export type NextItem = { observation: Observation; part: Part; value: string; left: number }

type Tally = { checked: number; right: number; wrong: number }

export type CheckSummary = {
  all: Tally
  unclear: number
  by_part: Record<Part, Tally>
  by_read_colour: Record<string, Tally>
  common_mistakes: { read: string; really: string; count: number }[]
}
