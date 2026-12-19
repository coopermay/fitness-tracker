"""Creating users (scripts/create_user.py, the tests)."""

from sqlmodel import Session, select

from app.auth import hash_password
from app.models import Gym, MuscleGroup, Settings, User

# Every user gets one gym; the UI hides the gym picker while there's only one.
DEFAULT_GYM_NAME = "Main gym"


def create_user(session: Session, username: str, password: str) -> User:
    """A new user with default settings and one gym. Flushes; the caller commits."""
    user = User(username=username.strip(), password_hash=hash_password(password))
    session.add(user)
    session.flush()  # assigns user.id
    session.add(Settings(user_id=user.id))
    session.add(Gym(user_id=user.id, name=DEFAULT_GYM_NAME))
    session.flush()
    return user


def copy_muscle_groups(session: Session, from_user_id: int, to_user_id: int) -> list[str]:
    """Give a user the other user's (non-archived) muscle group names. Returns the names."""
    names = session.exec(
        select(MuscleGroup.name)
        .where(MuscleGroup.user_id == from_user_id, MuscleGroup.archived == False)  # noqa: E712
        .order_by(MuscleGroup.id)
    ).all()
    for name in names:
        session.add(MuscleGroup(user_id=to_user_id, name=name))
    session.flush()
    return list(names)
