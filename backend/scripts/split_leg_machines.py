"""One-off data change, December 2026: two of the owner's machine names each covered two real machines.

Run from backend/:  uv run python -m scripts.split_leg_machines            (dry run: prints, changes nothing)
In Docker:          docker compose exec backend uv run --no-sync python -m scripts.split_leg_machines --apply

"Both-legs machine" and "Individual leg machine" were each used for a leg
extension and a leg press. Each one is renamed to its leg extension, a leg press
machine is created next to it, and the leg press sets move there. Nothing else in
a set changes. One transaction: any problem stops it and nothing is written.

Take a backup first (scripts/backup.sh). A second run changes nothing.
"""

import sys

from sqlmodel import Session, select

from app.db import engine
from app.models import Lift, Machine, User, WorkoutSet
from app.names import find_by_name

# old name -> (name for the leg extension, name for the leg press)
SPLITS = {
    "Both-legs machine": ("Leg extension - both legs", "Leg press - both legs"),
    "Individual leg machine": ("Leg extension - individual legs", "Leg press - individual legs"),
}


class Stop(Exception):
    """Something isn't as expected: nothing is written."""


def split(session: Session) -> None:
    owner_id = session.exec(select(User.id).order_by(User.id)).first()
    for old_name, (extension_name, press_name) in SPLITS.items():
        machine = find_by_name(session, Machine, old_name, user_id=owner_id)
        if machine is None:
            if find_by_name(session, Machine, extension_name, user_id=owner_id) is None:
                raise Stop(f"No machine named {old_name!r}")
            print(f"{old_name}: already split")
            continue
        for name in (extension_name, press_name):
            if find_by_name(session, Machine, name, user_id=owner_id) is not None:
                raise Stop(f"There is already a machine named {name!r}")
        if session.exec(select(Lift).where(Lift.strength_machine_id == machine.id)).first():
            raise Stop(f"A lift uses {old_name} for relative strength; set it to automatic first")

        rows = session.exec(
            select(WorkoutSet, Lift.name).join(Lift).where(WorkoutSet.machine_id == machine.id)
        ).all()
        if other := {name for _, name in rows} - {"Leg extension", "Leg press"}:
            raise Stop(f"{old_name} has sets of other lifts: {', '.join(sorted(other))}")

        press = Machine(user_id=owner_id, gym_id=machine.gym_id, name=press_name)
        machine.name = extension_name
        session.add_all([machine, press])
        session.flush()
        press_sets = [row for row, lift_name in rows if lift_name == "Leg press"]
        for row in press_sets:
            row.machine_id = press.id
            session.add(row)
        session.flush()
        print(f"{old_name}: {len(rows) - len(press_sets)} sets -> {extension_name}")
        print(f"{old_name}: {len(press_sets)} sets -> {press_name}")


def main() -> None:
    if sys.argv[1:] not in ([], ["--apply"]):
        sys.exit("Usage: python -m scripts.split_leg_machines [--apply]")
    with Session(engine) as session:
        try:
            split(session)
        except Stop as problem:
            session.rollback()
            sys.exit(f"Stopped, nothing was changed: {problem}")
        if sys.argv[1:]:
            session.commit()
            print("Done: changes saved.")
        else:
            session.rollback()
            print("Dry run: nothing was saved. Run again with --apply to save.")


if __name__ == "__main__":
    main()
