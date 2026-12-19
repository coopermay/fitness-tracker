"""Add a login.

Run from backend/:  uv run python -m scripts.create_user <username> <password>
In Docker:          docker compose exec backend uv run --no-sync python -m scripts.create_user mom mom

The new user gets default settings, one gym, and a copy of the owner's
muscle group names (no lifts, machines, sets or split).
"""

import sys

from sqlmodel import Session, select

from app.auth import find_user
from app.db import engine
from app.models import User
from app.users import copy_muscle_groups, create_user


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit("Usage: python -m scripts.create_user <username> <password>")
    username, password = sys.argv[1], sys.argv[2]
    with Session(engine) as session:
        if find_user(session, username) is not None:
            sys.exit(f"A user named '{username}' already exists.")
        owner_id = session.exec(select(User.id).order_by(User.id)).first()
        user = create_user(session, username, password)
        names = copy_muscle_groups(session, from_user_id=owner_id, to_user_id=user.id)
        session.commit()
        print(f"Created user '{user.username}' (id {user.id}) with muscle groups: {', '.join(names) or 'none'}")


if __name__ == "__main__":
    main()
