from datetime import date

from fastapi import APIRouter
from sqlmodel import select

from app.auth import CurrentUser
from app.db import SessionDep
from app.insights import muscle_group_sets, plateaued_lift_ids
from app.models import Lift, WorkoutSet
from app.schemas import Insights

router = APIRouter(prefix="/insights", tags=["insights"])


@router.get("", response_model=Insights)
def get_insights(session: SessionDep, user: CurrentUser, today: date | None = None):
    """Plateau flags, and sets per muscle group for the last two weeks.

    Pass `today` (YYYY-MM-DD) from the client: the server's clock may be in a
    different timezone than the person using the app. Defaults to the server's date.
    """
    today = today or date.today()
    sets = list(session.exec(select(WorkoutSet).where(WorkoutSet.user_id == user.id)))
    # Archived lifts are included: their recent sets were still trained.
    lifts = session.exec(select(Lift.id, Lift.muscle_group_id).where(Lift.user_id == user.id))
    return Insights(
        plateaued_lift_ids=plateaued_lift_ids(sets, today),
        muscle_group_sets=muscle_group_sets(sets, dict(lifts.all()), today),
    )
