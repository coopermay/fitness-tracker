from fastapi import APIRouter, HTTPException, Response

from app.auth import CurrentUser, SessionToken, end_session, find_user, start_session, verify_password
from app.db import SessionDep
from app.schemas import LoginBody, UserRead

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=UserRead)
def login(body: LoginBody, session: SessionDep, response: Response):
    """Check the username (case-insensitive) and password, then set the session cookie."""
    user = find_user(session, body.username)
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Wrong username or password")
    start_session(session, user, response)
    return user


@router.post("/logout", status_code=204)
def logout(session: SessionDep, token: SessionToken = None):
    """Log this device out. Fine to call when already logged out."""
    response = Response(status_code=204)
    end_session(session, token, response)
    return response


@router.get("/me", response_model=UserRead)
def me(user: CurrentUser):
    return user
