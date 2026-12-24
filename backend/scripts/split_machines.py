"""One-off data change, December 2026: some of the owner's machine names each covered two real machines.

Run from backend/:  uv run python -m scripts.split_machines            (dry run: prints, changes nothing)
In Docker:          docker compose exec backend uv run --no-sync python -m scripts.split_machines --apply

The lift tells which real machine a set was done on. The machine is renamed for
its first lift, a new machine is created for the other lift, and that lift's
sets move there. Nothing else in a set changes. Some machines are only renamed.
One transaction: any problem stops it and nothing is written.

Take a backup first (scripts/backup.sh). A second run changes nothing.
"""

import sys

from sqlmodel import Session, select

from app.db import engine
from app.models import Lift, Machine, User, WorkoutSet
from app.names import find_by_name

# old name -> {lift: machine name}. The first one keeps the machine, the second gets a new one.
SPLITS = {
    "Both-legs machine": {
        "Leg extension": "Leg extension - both legs",
        "Leg press": "Leg press - both legs",
    },
    "Individual leg machine": {
        "Leg extension": "Leg extension - individual legs",
        "Leg press": "Leg press - individual legs",
    },
    "Decline machine": {
        "Decline bench": "Decline bench press",
        "Abdominal crunch": "Decline ab bench",
    },
    "Individual cable": {
        "Lat pulldown": "Lat pulldown - rec",
        "Row": "Cable row - rec",
    },
}

RENAMES = {
    "Power tower - dual pulley": "Jungle cable - dual pulley",
    "Power tower - single pulley": "Jungle cable - single pulley",
    "Power Tower": "Jungle cable",
}


class Stop(Exception):
    """Something isn't as expected: nothing is written."""


def find_undone(session: Session, owner_id: int, old_name: str, new_names: list[str]) -> Machine | None:
    """The machine still to change, or None if this change was already made."""
    machine = find_by_name(session, Machine, old_name, user_id=owner_id)
    taken = [n for n in new_names if find_by_name(session, Machine, n, user_id=owner_id) is not None]
    if machine is None:
        if len(taken) != len(new_names):
            raise Stop(f"No machine named {old_name!r}")
        print(f"{old_name}: already done")
        return None
    if taken:
        raise Stop(f"There is already a machine named {taken[0]!r}")
    return machine


def split(session: Session, owner_id: int, old_name: str, names: dict[str, str]) -> None:
    machine = find_undone(session, owner_id, old_name, list(names.values()))
    if machine is None:
        return
    # Lifts whose relative strength is set to this machine: the choice follows the lift.
    choosers = session.exec(select(Lift).where(Lift.strength_machine_id == machine.id)).all()
    rows = session.exec(
        select(WorkoutSet, Lift.name).join(Lift).where(WorkoutSet.machine_id == machine.id)
    ).all()
    lift_names = {lift_name for _, lift_name in rows} | {lift.name for lift in choosers}
    if other := lift_names - names.keys():
        raise Stop(f"{old_name} is used by other lifts: {', '.join(sorted(other))}")

    (_, kept_name), (moved_lift, new_name) = names.items()
    new = Machine(user_id=owner_id, gym_id=machine.gym_id, name=new_name)
    machine.name = kept_name
    session.add_all([machine, new])
    session.flush()
    moved = [row for row, lift_name in rows if lift_name == moved_lift]
    for row in moved:
        row.machine_id = new.id
        session.add(row)
    for lift in choosers:
        if lift.name == moved_lift:
            lift.strength_machine_id = new.id
            session.add(lift)
        print(f"{old_name}: {lift.name} keeps using {names[lift.name]} for relative strength")
    session.flush()
    print(f"{old_name}: {len(rows) - len(moved)} sets -> {kept_name}")
    print(f"{old_name}: {len(moved)} sets -> {new_name}")


def change(session: Session) -> None:
    owner_id = session.exec(select(User.id).order_by(User.id)).first()
    for old_name, names in SPLITS.items():
        split(session, owner_id, old_name, names)
    for old_name, new_name in RENAMES.items():
        machine = find_undone(session, owner_id, old_name, [new_name])
        if machine is not None:
            machine.name = new_name
            session.add(machine)
            session.flush()
            print(f"{old_name}: renamed to {new_name}")


def main() -> None:
    if sys.argv[1:] not in ([], ["--apply"]):
        sys.exit("Usage: python -m scripts.split_machines [--apply]")
    with Session(engine) as session:
        try:
            change(session)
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
