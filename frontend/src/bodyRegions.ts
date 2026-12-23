// Which part of the body figure to highlight for a muscle group.
// Muscle groups are user-named, so this matches on keywords in the name.

export type BodyRegion =
  | 'chest'
  | 'back'
  | 'shoulders'
  | 'biceps'
  | 'triceps'
  | 'forearms'
  | 'abs'
  | 'adductors'
  | 'glutes'
  | 'hamstrings'
  | 'calves'
  | 'quads'
  | 'arms'
  | 'legs'

// Checked in order; the first region with a matching keyword wins.
const KEYWORDS: [BodyRegion, string[]][] = [
  ['chest', ['chest', 'pec']],
  ['back', ['back', 'lat', 'trap']],
  ['shoulders', ['shoulder', 'delt']],
  ['biceps', ['bicep']],
  ['triceps', ['tricep']],
  ['forearms', ['forearm', 'grip', 'wrist']],
  ['abs', ['abs', 'abdom', 'core', 'oblique', 'belly', 'stomach']],
  // Before glutes, so "Hip adductors" is the inner thigh, not the glutes.
  ['adductors', ['adductor', 'inner thigh', 'groin']],
  ['glutes', ['glute', 'butt', 'hip', 'abductor']],
  ['hamstrings', ['hamstring']],
  ['calves', ['calf', 'calves']],
  ['quads', ['quad']],
  // The whole arm or leg, for people who keep one group for it.
  ['arms', ['arms']],
  ['legs', ['leg', 'thigh']],
]

// "Chest" -> 'chest', "Lats" -> 'back', "Cardio" -> null (no highlight)
export function regionForMuscleGroup(name: string): BodyRegion | null {
  const lower = name.toLowerCase()
  const match = KEYWORDS.find(([, words]) => words.some((word) => lower.includes(word)))
  return match ? match[0] : null
}

// The parts of the figure drawings (their `slug` in bodyArt/figures.ts) that
// belong to each region. Some parts only exist on the front or the back
// drawing; each drawing lights the ones it has.
export const REGION_PARTS: Record<BodyRegion, string[]> = {
  chest: ['chest'],
  back: ['trapezius', 'upper-back', 'lower-back'],
  shoulders: ['deltoids'],
  biceps: ['biceps'],
  triceps: ['triceps'],
  forearms: ['forearm'],
  abs: ['abs', 'obliques'],
  adductors: ['adductors'],
  glutes: ['gluteal'],
  hamstrings: ['hamstring'],
  calves: ['calves'],
  quads: ['quadriceps'],
  arms: ['biceps', 'triceps', 'forearm'],
  // The whole lower body, front and back, for people who keep one "Legs" group.
  legs: ['quadriceps', 'adductors', 'tibialis', 'calves', 'hamstring', 'gluteal'],
}
