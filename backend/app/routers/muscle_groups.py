from fastapi import APIRouter, Response
from sqlmodel import col, func, select

from app.auth import CurrentUser
from app.db import SessionDep
from app.metadata import create_or_restore, get_or_404, update_item
from app.models import Lift, MuscleGroup, WorkoutSet
from app.schemas import MetadataUpdate, MuscleGroupCreate, MuscleGroupListItem, MuscleGroupRead

router = APIRouter(prefix="/muscle-groups", tags=["muscle groups"])


@router.get("", response_model=list[MuscleGroupListItem])
def list_muscle_groups(session: SessionDep, user: CurrentUser, include_archived: bool = False):
    """Each group includes `last_performed_on`, which Home uses to order its rows."""
    last_performed_on = func.max(WorkoutSet.performed_on)
    statement = (
        select(MuscleGroup, last_performed_on)
        .outerjoin(Lift, col(Lift.muscle_group_id) == MuscleGroup.id)
        .outerjoin(WorkoutSet, col(WorkoutSet.lift_id) == Lift.id)
        .where(MuscleGroup.user_id == user.id)
        .group_by(MuscleGroup.id)
        .order_by(MuscleGroup.id)
    )
    if not include_archived:
        statement = statement.where(MuscleGroup.archived == False)  # noqa: E712 (SQL comparison)
    return [
        MuscleGroupListItem(**MuscleGroupRead.model_validate(group).model_dump(), last_performed_on=last_date)
        for group, last_date in session.exec(statement)
    ]


@router.post("", response_model=MuscleGroupRead, status_code=201)
def create_muscle_group(
    body: MuscleGroupCreate, session: SessionDep, user: CurrentUser, response: Response
):
    """Returns 201 if created, or 200 with the existing (unarchived) item if the name is taken."""
    muscle_group, created = create_or_restore(session, MuscleGroup, body.name, user_id=user.id)
    if not created:
        response.status_code = 200
    return muscle_group


@router.patch("/{muscle_group_id}", response_model=MuscleGroupRead)
def update_muscle_group(
    muscle_group_id: int, body: MetadataUpdate, session: SessionDep, user: CurrentUser
):
    muscle_group = get_or_404(session, MuscleGroup, muscle_group_id, user.id)
    return update_item(session, muscle_group, body, user_id=user.id)
