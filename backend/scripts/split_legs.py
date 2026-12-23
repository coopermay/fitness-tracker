"""One-off data change for the single-muscle groups (design decision 48), December 2026.

Run from backend/:  uv run python -m scripts.split_legs            (dry run: prints, changes nothing)
In Docker:          docker compose exec backend uv run --no-sync python -m scripts.split_legs --apply

What it does, in one transaction (any problem stops it and nothing is written):
1. Every user gets the starter muscle groups they don't have yet.
2. The owner only:
   - each Legs lift moves to its own muscle group,
   - the lifts below get their "also works" groups,
   - Sunday and Wednesday in the weekly split get the new leg groups,
   - Legs is archived (its sets stay with the lifts that moved).
Other users' lifts, sets and splits aren't touched.

Take a backup first (scripts/backup.sh). Running it twice is safe: the second
run finds everything already done and changes nothing.
"""

import sys

from sqlmodel import Session, select

from app.db import engine
from app.models import Lift, MuscleGroup, SplitDay, User
from app.names import find_by_name
from app.users import add_starter_muscle_groups

# The owner's Legs lifts and where each goes.
MOVES = {
    "Leg extension": "Quads",
    "Leg press": "Quads",
    "Pendulum Squat": "Quads",
    "Knee raises": "Quads",
    "Hamstring curl": "Hamstrings",
    "Hip thrust": "Glutes",
    "Calf raises": "Calves",
}

# The other muscle groups each lift works (the owner's lifts, by name).
ALSO_WORKS = {
    "Leg press": ["Glutes", "Hamstrings"],
    "Pendulum Squat": ["Glutes", "Hamstrings"],
    "Hip thrust": ["Hamstrings"],
    "Bench": ["Triceps", "Shoulders"],
    "Dips": ["Triceps"],
    "Row": ["Biceps"],
    "Lat pulldown": ["Biceps"],
    "Back extension": ["Glutes", "Hamstrings"],
}

# Weekdays (Monday = 0) whose muscle groups are replaced; other days are left as they are.
SPLIT = {
    6: ["Quads", "Calves", "Abs"],  # Sunday
    2: ["Quads", "Hamstrings", "Abs", "Glutes"],  # Wednesday
}

WEEKDAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


class Stop(Exception):
    """Something isn't as expected: nothing is written."""


def group(session: Session, user_id: int, name: str) -> MuscleGroup:
    found = find_by_name(session, MuscleGroup, name, user_id=user_id)
    if found is None:
        raise Stop(f"No muscle group named {name!r}")
    return found


def lift_by_name(session: Session, user_id: int, name: str) -> Lift:
    """The user's lift with this name. Names are only unique per group, so two is a problem."""
    lifts = [
        lift
        for lift in session.exec(select(Lift).where(Lift.user_id == user_id))
        if lift.name.strip().lower() == name.lower()
    ]
    if len(lifts) != 1:
        raise Stop(f"Expected one lift named {name!r}, found {len(lifts)}")
    return lifts[0]


def migrate(session: Session) -> None:
    users = list(session.exec(select(User).order_by(User.id)))
    for user in users:
        added = add_starter_muscle_groups(session, user.id)
        print(f"User {user.id} ({user.username or 'owner'}): added {', '.join(added) or 'nothing'}")

    owner_id = users[0].id
    legs = find_by_name(session, MuscleGroup, "Legs", user_id=owner_id)

    for lift_name, target_name in MOVES.items():
        lift = lift_by_name(session, owner_id, lift_name)
        target = group(session, owner_id, target_name)
        if lift.muscle_group_id == target.id:
            print(f"  {lift.name}: already in {target.name}")
            continue
        if legs is None or lift.muscle_group_id != legs.id:
            raise Stop(f"{lift.name} isn't in Legs (muscle group {lift.muscle_group_id})")
        clash = find_by_name(session, Lift, lift.name, muscle_group_id=target.id)
        if clash is not None:
            raise Stop(f"{target.name} already has a lift named {clash.name!r}")
        lift.muscle_group_id = target.id
        session.add(lift)
        print(f"  {lift.name}: Legs -> {target.name}")

    for lift_name, group_names in ALSO_WORKS.items():
        lift = lift_by_name(session, owner_id, lift_name)
        ids = [group(session, owner_id, name).id for name in group_names]
        ids = [group_id for group_id in ids if group_id != lift.muscle_group_id]
        if lift.also_works_ids != ids:
            lift.also_works_ids = ids
            session.add(lift)
        print(f"  {lift.name} also works {', '.join(group_names)}")

    for weekday, group_names in SPLIT.items():
        old = list(session.exec(select(SplitDay).where(SplitDay.user_id == owner_id, SplitDay.weekday == weekday)))
        old_names = [session.get(MuscleGroup, row.muscle_group_id).name for row in old]
        for row in old:
            session.delete(row)
        session.flush()
        for name in group_names:
            session.add(SplitDay(user_id=owner_id, weekday=weekday, muscle_group_id=group(session, owner_id, name).id))
        print(f"  Split {WEEKDAY_NAMES[weekday]}: {', '.join(old_names) or 'rest'} -> {', '.join(group_names)}")

    if legs is not None and not legs.archived:
        session.flush()
        left = [
            lift.name
            for lift in session.exec(select(Lift).where(Lift.muscle_group_id == legs.id))
            if not lift.archived
        ]
        if left:
            raise Stop(f"Legs still has lifts, so it wasn't archived: {', '.join(left)}")
        legs.archived = True
        session.add(legs)
        print("  Legs: archived")
    session.flush()


def main() -> None:
    apply = sys.argv[1:] == ["--apply"]
    if sys.argv[1:] not in ([], ["--apply"]):
        sys.exit("Usage: python -m scripts.split_legs [--apply]")
    with Session(engine) as session:
        try:
            migrate(session)
        except Stop as problem:
            session.rollback()
            sys.exit(f"Stopped, nothing was changed: {problem}")
        if apply:
            session.commit()
            print("Done: changes saved.")
        else:
            session.rollback()
            print("Dry run: nothing was saved. Run again with --apply to save.")


if __name__ == "__main__":
    main()
