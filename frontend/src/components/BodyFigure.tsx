import type { Sex } from '../api/types'
import { FIGURES, type FigurePart } from '../bodyArt/figures'
import type { BodyRegion } from '../bodyRegions'
import styles from './BodyFigure.module.css'

interface BodyFigureProps {
  region: BodyRegion | null // the muscles to light up; null lights nothing
  sex: Sex | null // which body to draw; null draws the male one
}

interface Look {
  view: 'front' | 'back'
  lit: string[] // parts drawn in the accent colour
  focus: string[] // parts the zoom is centred on
  height?: number // how much of the body's height (1448 units) shows; default ZOOM_HEIGHT
}

// One zoom for every row, so they look like a set: about a quarter of the
// body's height, enough to see the muscle and a little around it.
const ZOOM_HEIGHT = 400

// What each region lights up, and where the zoom goes. Back, triceps, glutes,
// hamstrings and calves are seen from behind.
const LOOKS: Record<BodyRegion, Look> = {
  chest: { view: 'front', lit: ['chest'], focus: ['chest'] },
  back: { view: 'back', lit: ['trapezius', 'upper-back', 'lower-back'], focus: ['upper-back'] },
  shoulders: { view: 'front', lit: ['deltoids'], focus: ['deltoids'] },
  biceps: { view: 'front', lit: ['biceps'], focus: ['biceps'] },
  triceps: { view: 'back', lit: ['triceps'], focus: ['triceps'] },
  forearms: { view: 'front', lit: ['forearm'], focus: ['forearm'] },
  abs: { view: 'front', lit: ['abs', 'obliques'], focus: ['abs'] },
  glutes: { view: 'back', lit: ['gluteal'], focus: ['gluteal'] },
  hamstrings: { view: 'back', lit: ['hamstring'], focus: ['hamstring'] },
  calves: { view: 'back', lit: ['calves'], focus: ['calves'] },
  // Zoomed out further than the rest, so the whole leg shows, thighs to calves.
  legs: {
    view: 'front',
    lit: ['quadriceps', 'adductors', 'tibialis', 'calves'],
    focus: ['quadriceps', 'calves'],
    height: 600,
  },
}

// A group the app doesn't recognise (e.g. "Cardio"): the torso, nothing lit.
const NO_REGION: Look = { view: 'front', lit: [], focus: ['chest', 'abs'] }

// An anatomical figure zoomed onto one muscle group, which is lit in the accent
// colour. It fills whatever box the CSS gives it: the zoom fits the box's
// height and the sides are cropped evenly around the muscle.
export function BodyFigure({ region, sex }: BodyFigureProps) {
  const look = region ? LOOKS[region] : NO_REGION
  const parts = FIGURES[`${sex === 'female' ? 'female' : 'male'}-${look.view}`]

  const [x1, y1, x2, y2] = boundingBox(parts.filter((part) => look.focus.includes(part.slug)))
  const height = look.height ?? ZOOM_HEIGHT
  // A viewBox much wider than any row, with "slice" scaling: the height fits
  // the row exactly and the extra width is cut off equally on both sides.
  const width = height * 4
  const viewBox = `${(x1 + x2 - width) / 2} ${(y1 + y2 - height) / 2} ${width} ${height}`

  return (
    <svg className={styles.figure} viewBox={viewBox} preserveAspectRatio="xMidYMid slice" aria-hidden="true">
      {parts.flatMap((part) =>
        part.paths.map((d, i) => (
          <path key={`${part.slug}-${i}`} d={d} className={partClass(part.slug, look)} />
        )),
      )}
    </svg>
  )
}

function partClass(slug: string, look: Look): string {
  if (look.lit.includes(slug)) {
    return styles.lit
  }
  return slug === 'hair' ? styles.hair : styles.part
}

// The box around several parts: [left, top, right, bottom].
function boundingBox(parts: FigurePart[]): [number, number, number, number] {
  return [
    Math.min(...parts.map((part) => part.box[0])),
    Math.min(...parts.map((part) => part.box[1])),
    Math.max(...parts.map((part) => part.box[2])),
    Math.max(...parts.map((part) => part.box[3])),
  ]
}
