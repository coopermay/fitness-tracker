"""Plateau flags and sets per muscle group, computed from set history."""

from datetime import date, timedelta

from app.calendar import find_pr_set_ids
from app.models import WorkoutSet
from app.schemas import MuscleGroupSets

PLATEAU_WINDOW_DAYS = 21  # "the last 3 weeks", including today
WEEK_DAYS = 7  # "the last 7 days", including today


def plateaued_lift_ids(sets: list[WorkoutSet], today: date) -> list[int]:
    """Lifts trained in the last 3 weeks without a single PR in that time.

    Uses the same PR rule as the calendar (first set at a weight counts).
    """
    pr_ids = find_pr_set_ids(sets)
    window_start = today - timedelta(days=PLATEAU_WINDOW_DAYS - 1)
    trained: set[int] = set()
    had_pr: set[int] = set()
    for workout_set in sets:
        day = workout_set.performed_on
        if day is not None and window_start <= day <= today:
            trained.add(workout_set.lift_id)
            if workout_set.id in pr_ids:
                had_pr.add(workout_set.lift_id)
    return sorted(trained - had_pr)


def muscle_group_sets(
    sets: list[WorkoutSet], group_of_lift: dict[int, int], today: date
) -> list[MuscleGroupSets]:
    """Sets per muscle group in the last 7 days (today included) and the 7 days before.

    Only groups with a set in those 14 days. Undated sets can't be placed, so
    they're left out, as is anything dated after today.
    """
    recent_start = today - timedelta(days=WEEK_DAYS - 1)
    previous_start = recent_start - timedelta(days=WEEK_DAYS)
    counts: dict[int, list[int]] = {}  # muscle group id -> [last 7 days, the 7 before]
    for workout_set in sets:
        day = workout_set.performed_on
        if day is None or not previous_start <= day <= today:
            continue
        group_counts = counts.setdefault(group_of_lift[workout_set.lift_id], [0, 0])
        group_counts[0 if day >= recent_start else 1] += 1
    return [
        MuscleGroupSets(muscle_group_id=group_id, last_7_days=recent, previous_7_days=previous)
        for group_id, (recent, previous) in sorted(counts.items())
    ]
