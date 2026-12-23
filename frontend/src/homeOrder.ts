// The order of the muscle groups on Home: a queue of what's due.

import type { MuscleGroup } from './api/types'
import { addDays, parseIsoDate, toIsoDate } from './dates'

// A group with no set in this many days drops to the bottom, so a muscle you
// don't train (or stopped training) doesn't sit at the top of the queue forever.
// A group you've never trained gets the same time from when it was added.
export const DROP_AFTER_DAYS = 30

// 1. Today's groups from the weekly split, in their usual order.
// 2. The queue: groups you haven't trained yet (added in the last 30 days)
//    first, then the rest, least recently trained first.
// 3. Groups with nothing in the last 30 days, in their usual order.
// "Usual order" is the order the API sends (creation order); every sort below
// is stable, so it also breaks ties.
export function homeOrder(groups: MuscleGroup[], todaysIds: Set<number>, todayIso: string): MuscleGroup[] {
  const cutoff = toIsoDate(addDays(parseIsoDate(todayIso), -DROP_AFTER_DAYS))
  // The day a group last "happened": its latest set, or the day it was added.
  const lastActive = (group: MuscleGroup) => group.last_performed_on ?? toIsoDate(new Date(group.created_at))

  const today = groups.filter((group) => todaysIds.has(group.id))
  const rest = groups.filter((group) => !todaysIds.has(group.id))
  const queue = rest
    .filter((group) => lastActive(group) >= cutoff)
    // Never trained ('' sorts first), then the oldest last set first.
    .sort((a, b) => (a.last_performed_on ?? '').localeCompare(b.last_performed_on ?? ''))
  const dropped = rest.filter((group) => lastActive(group) < cutoff)
  return [...today, ...queue, ...dropped]
}
