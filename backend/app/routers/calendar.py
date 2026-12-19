from fastapi import APIRouter
from sqlmodel import select

from app.auth import CurrentUser
from app.calendar import build_calendar
from app.db import SessionDep
from app.models import Lift, Machine, WorkoutSet
from app.schemas import CalendarDay

router = APIRouter(prefix="/calendar", tags=["calendar"])


@router.get("", response_model=list[CalendarDay])
def get_calendar(session: SessionDep, user: CurrentUser):
    """Every day with logged sets, newest first, with each set's PR flag.

    Includes archived lifts and machines. Undated sets are left out (but still
    count as earlier history when deciding PRs).
    """
    sets = list(session.exec(select(WorkoutSet).where(WorkoutSet.user_id == user.id)))
    lifts = session.exec(select(Lift).where(Lift.user_id == user.id))
    machines = session.exec(select(Machine).where(Machine.user_id == user.id))
    return build_calendar(
        sets, {lift.id: lift for lift in lifts}, {machine.id: machine for machine in machines}
    )
