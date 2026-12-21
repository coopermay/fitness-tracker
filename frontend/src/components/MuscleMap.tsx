import { Link, useNavigate } from 'react-router'
import type { MuscleGroup, MuscleGroupSets, Sex } from '../api/types'
import { boundingBox, FIGURES } from '../bodyArt/figures'
import { REGION_PARTS, regionForMuscleGroup } from '../bodyRegions'
import { heatLevel } from '../calendar'
import styles from './MuscleMap.module.css'

interface MuscleMapProps {
  muscleGroups: MuscleGroup[] // the ones on Home (not archived)
  sets: MuscleGroupSets[] // from GET /insights; groups with no recent sets are left out of it
  sex: Sex | null // which body to draw; null draws the male one
}

// One part of the drawings (e.g. 'chest'): how many sets trained it, and the
// muscle group a tap on it opens.
interface PartInfo {
  sets: number
  groupId: number
  regionSize: number // how many parts that group's region covers
}

// Insights' "Last 7 days": the whole body from the front and the back, each
// muscle shaded by how many sets it got, then a row per muscle group with the
// count and how it compares with the 7 days before.
export function MuscleMap({ muscleGroups, sets, sex }: MuscleMapProps) {
  const navigate = useNavigate()

  const rows = muscleGroups.map((group) => {
    const counts = sets.find((item) => item.muscle_group_id === group.id)
    return { group, recent: counts?.last_7_days ?? 0, previous: counts?.previous_7_days ?? 0 }
  })

  // Give each group's sets to every part of the drawings in its region. Two
  // groups can share a part ("Legs" and "Glutes" both cover the glutes): their
  // sets add up.
  const parts = new Map<string, PartInfo>()
  for (const { group, recent } of rows) {
    const region = regionForMuscleGroup(group.name)
    const slugs = region ? REGION_PARTS[region] : []
    for (const slug of slugs) {
      const part = parts.get(slug) ?? { sets: 0, groupId: group.id, regionSize: slugs.length }
      part.sets += recent
      // A tap opens the more specific group: "Glutes" rather than "Legs".
      if (slugs.length < part.regionSize) {
        part.groupId = group.id
        part.regionSize = slugs.length
      }
      parts.set(slug, part)
    }
  }
  const busiest = Math.max(0, ...[...parts.values()].map((part) => part.sets))
  const body = sex === 'female' ? 'female' : 'male'

  return (
    <div className={styles.card}>
      {/* Hidden from screen readers: the rows below say the same in words. */}
      <div className={styles.figures} aria-hidden="true">
        {(['front', 'back'] as const).map((view) => {
          const figure = FIGURES[`${body}-${view}`]
          const [x1, y1, x2, y2] = boundingBox(figure)
          return (
            <svg key={view} className={styles.figure} viewBox={`${x1} ${y1} ${x2 - x1} ${y2 - y1}`}>
              {figure.flatMap((part) => {
                const info = parts.get(part.slug)
                return part.paths.map((d, i) => (
                  <path
                    key={`${part.slug}-${i}`}
                    d={d}
                    className={partClass(part.slug, info, busiest)}
                    onClick={info && (() => navigate(`/muscle-groups/${info.groupId}`))}
                  />
                ))
              })}
            </svg>
          )
        })}
      </div>

      <ul className={styles.rows}>
        {rows.map(({ group, recent, previous }) => (
          <li key={group.id}>
            <Link className={styles.row} to={`/muscle-groups/${group.id}`}>
              <span className={styles.name}>{group.name}</span>
              <span className={recent === 0 ? styles.none : styles.count}>
                {recent} {recent === 1 ? 'set' : 'sets'}
              </span>
              {/* How far up or down on the 7 days before: a green or red arrow
                  and the difference. Nothing when the two are the same. */}
              {recent !== previous && (
                <span className={recent > previous ? styles.up : styles.down}>
                  {/* role="img" + aria-label: a screen reader says "up" or "down" for the arrow. */}
                  <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor"
                    strokeWidth="3" strokeLinecap="round" strokeLinejoin="round"
                    role="img" aria-label={recent > previous ? 'up' : 'down'}>
                    <path d={recent > previous ? 'M12 19V5M5 12l7-7 7 7' : 'M12 5v14M5 12l7 7 7-7'} />
                  </svg>
                  {Math.abs(recent - previous)}
                </span>
              )}
            </Link>
          </li>
        ))}
      </ul>
    </div>
  )
}

// A tracked muscle gets its shade (level 0 to 4, like the calendar's squares);
// the rest of the body stays plain.
function partClass(slug: string, info: PartInfo | undefined, busiest: number): string {
  if (info) {
    return `${styles.muscle} ${styles[`level${heatLevel(info.sets, busiest)}`]}`
  }
  return slug === 'hair' ? styles.hair : styles.part
}
