"""Creating users (scripts/create_user.py, the tests)."""

from sqlmodel import Session

from app.auth import hash_password
from app.models import Gym, MuscleGroup, Settings, User
from app.names import find_by_name

# Every user gets one gym; the UI hides the gym picker while there's only one.
DEFAULT_GYM_NAME = "Main gym"

# The muscle groups a new account starts with, in Home's default order. Each
# one matches a part of the body drawings (frontend/src/bodyRegions.ts).
STARTER_MUSCLE_GROUPS = [
    "Chest", "Back", "Shoulders", "Biceps", "Triceps", "Forearms", "Abs",
    "Glutes", "Quads", "Hamstrings", "Adductors", "Calves",
]


def create_user(session: Session, username: str, password: str) -> User:
    """A new user with default settings and one gym. Flushes; the caller commits."""
    user = User(username=username.strip(), password_hash=hash_password(password))
    session.add(user)
    session.flush()  # assigns user.id
    session.add(Settings(user_id=user.id))
    session.add(Gym(user_id=user.id, name=DEFAULT_GYM_NAME))
    session.flush()
    return user


def add_starter_muscle_groups(session: Session, user_id: int) -> list[str]:
    """Give a user every starter muscle group they don't have yet. Returns the names added.

    A name they already have (any case, even archived) is skipped and left as it is.
    Flushes; the caller commits.
    """
    added = []
    for name in STARTER_MUSCLE_GROUPS:
        if find_by_name(session, MuscleGroup, name, user_id=user_id) is None:
            session.add(MuscleGroup(user_id=user_id, name=name))
            added.append(name)
    session.flush()
    return added
