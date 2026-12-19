from datetime import date

from fastapi import APIRouter
from sqlmodel import select

from app.auth import CurrentUser
from app.body import build_body_stats
from app.db import SessionDep
from app.models import Lift, Machine, Settings, WorkoutSet
from app.schemas import BodyStats, StandardGuide
from app.standards import standards_guide

router = APIRouter(prefix="/body", tags=["body"])


@router.get("", response_model=BodyStats)
def get_body_stats(session: SessionDep, user: CurrentUser, today: date | None = None):
    """Age, calorie targets, protein range and relative strength.

    The inputs (sex, birth date, height, weight, activity level) are edited
    through PATCH /settings. Pass `today` from the client for the age.
    """
    return build_body_stats(
        settings=session.get(Settings, user.id),
        today=today or date.today(),
        sets=list(session.exec(select(WorkoutSet).where(WorkoutSet.user_id == user.id))),
        lifts_by_id={
            lift.id: lift for lift in session.exec(select(Lift).where(Lift.user_id == user.id))
        },
        machines_by_id={
            m.id: m for m in session.exec(select(Machine).where(Machine.user_id == user.id))
        },
    )


@router.get("/standards", response_model=list[StandardGuide])
def get_strength_standards(user: CurrentUser):
    """Which lifts get a grade on Insights, how they're matched, and the thresholds."""
    return standards_guide()
