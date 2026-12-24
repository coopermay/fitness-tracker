from datetime import date

from fastapi import APIRouter, Response
from sqlmodel import select

from app.auth import CurrentUser
from app.db import SessionDep
from app.metadata import create_or_restore, get_or_404, list_items, update_item
from app.models import Gym, Lift, Machine, Settings, WorkoutSet
from app.schemas import MachineCreate, MachineRead, MetadataUpdate, TodayLift
from app.today import build_machine_lifts

router = APIRouter(prefix="/machines", tags=["machines"])


@router.get("", response_model=list[MachineRead])
def list_machines(
    session: SessionDep, user: CurrentUser, gym_id: int | None = None, include_archived: bool = False
):
    return list_items(session, Machine, user.id, include_archived, gym_id=gym_id)


@router.post("", response_model=MachineRead, status_code=201)
def create_machine(body: MachineCreate, session: SessionDep, user: CurrentUser, response: Response):
    """Returns 201 if created, or 200 with the existing (unarchived) machine if the name is taken in this gym."""
    get_or_404(session, Gym, body.gym_id, user.id)
    machine, created = create_or_restore(
        session, Machine, body.name, user_id=user.id, gym_id=body.gym_id
    )
    if not created:
        response.status_code = 200
    return machine


@router.patch("/{machine_id}", response_model=MachineRead)
def update_machine(machine_id: int, body: MetadataUpdate, session: SessionDep, user: CurrentUser):
    machine = get_or_404(session, Machine, machine_id, user.id)
    return update_item(session, machine, body, gym_id=machine.gym_id)


@router.get("/{machine_id}/lifts", response_model=list[TodayLift])
def list_machine_lifts(
    machine_id: int, session: SessionDep, user: CurrentUser, today: date | None = None
):
    """What you do on this machine: each lift with your best set and goal there.

    `today` works as in GET /today: the phone's date, defaulting to the server's.
    """
    machine = get_or_404(session, Machine, machine_id, user.id)
    settings = session.get(Settings, user.id)
    return build_machine_lifts(
        machine=machine,
        today=today or date.today(),
        sets=list(session.exec(select(WorkoutSet).where(WorkoutSet.user_id == user.id))),
        lifts=list(session.exec(select(Lift).where(Lift.user_id == user.id))),
        rep_min=settings.rep_range_min,
        rep_max=settings.rep_range_max,
    )
