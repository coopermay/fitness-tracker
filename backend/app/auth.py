"""Logins: password hashing, session tokens and the CurrentUser dependency.

Logging in creates a LoginSession and puts a random token in an HttpOnly
cookie. Only a SHA-256 hash of the token is stored, so a database backup
can't be used to log in. The session is pending until the owner approves it
by email (app/approvals.py). Every data endpoint takes `user: CurrentUser`
(approved sessions only) and only reads or writes that user's rows.
"""

import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import Cookie, Depends, HTTPException, Response
from sqlalchemy import func
from sqlmodel import Session, select

from app.approvals import APPROVAL_LINK_LIFETIME
from app.db import SessionDep
from app.models import LoginSession, User

SESSION_COOKIE = "lift_session"
# Stay logged in on a device for about a year (it's an app on your phone).
SESSION_LIFETIME = timedelta(days=365)

# scrypt cost settings (Python's standard library; OWASP's minimum for scrypt).
SCRYPT_N, SCRYPT_R, SCRYPT_P = 2**14, 8, 1


def _scrypt(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return f"scrypt${salt.hex()}${_scrypt(password, salt).hex()}"


def verify_password(password: str, stored: str) -> bool:
    _, salt_hex, digest_hex = stored.split("$")
    candidate = _scrypt(password, bytes.fromhex(salt_hex))
    return hmac.compare_digest(candidate, bytes.fromhex(digest_hex))


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def find_user(session: Session, username: str) -> User | None:
    """Case-insensitive after trimming, like the uq_users_username index."""
    statement = select(User).where(
        func.lower(func.trim(User.username)) == username.strip().lower()
    )
    return session.exec(statement).first()


def start_session(
    session: Session, user: User, response: Response, user_agent: str | None, ip_address: str | None
) -> tuple[LoginSession, str]:
    """A pending login for this device. Returns it and the token for the approval link."""
    token = secrets.token_urlsafe(32)
    approval_token = secrets.token_urlsafe(32)
    now = datetime.now(UTC)
    login = LoginSession(
        user_id=user.id,
        token_hash=hash_token(token),
        expires_at=now + SESSION_LIFETIME,
        approval_token_hash=hash_token(approval_token),
        approval_expires_at=now + APPROVAL_LINK_LIFETIME,
        user_agent=(user_agent or "")[:500] or None,
        ip_address=(ip_address or "")[:64] or None,
    )
    session.add(login)
    session.commit()
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=int(SESSION_LIFETIME.total_seconds()),
        httponly=True,  # page scripts can't read it
        secure=True,  # HTTPS only (browsers allow it on http://localhost too)
        samesite="lax",  # not sent on other sites' POST/PATCH/DELETE requests
    )
    return login, approval_token


def recent_login_count(session: Session, user: User) -> int:
    """This user's logins (each sent an approval email) in the last hour. Per user, so
    someone using the blank owner login can't use up Mom's allowance too."""
    since = datetime.now(UTC) - timedelta(hours=1)
    statement = select(func.count()).where(
        LoginSession.user_id == user.id, LoginSession.created_at > since
    )
    return session.exec(statement).one()


def is_pending(login: LoginSession) -> bool:
    return login.approved_at is None


def approval_expired(login: LoginSession) -> bool:
    return login.approved_at is None and login.approval_expires_at <= datetime.now(UTC)


def find_login(session: Session, token: str | None) -> LoginSession | None:
    """This device's unexpired login (approved or not), from the cookie's token."""
    if token is None:
        return None
    statement = select(LoginSession).where(
        LoginSession.token_hash == hash_token(token),
        LoginSession.expires_at > datetime.now(UTC),
    )
    return session.exec(statement).first()


def end_session(session: Session, token: str | None, response: Response) -> None:
    if token is not None:
        login = session.exec(
            select(LoginSession).where(LoginSession.token_hash == hash_token(token))
        ).first()
        if login is not None:
            session.delete(login)
            session.commit()
    response.delete_cookie(SESSION_COOKIE, httponly=True, secure=True, samesite="lax")


SessionToken = Annotated[str | None, Cookie(alias=SESSION_COOKIE)]


def get_current_user(session: SessionDep, token: SessionToken = None) -> User:
    """The logged-in user, or 401. A login still waiting for approval doesn't count."""
    login = find_login(session, token)
    if login is None or is_pending(login):
        raise HTTPException(status_code=401, detail="Not logged in")
    return session.get(User, login.user_id)


# Use as a route parameter type: `user: CurrentUser`.
CurrentUser = Annotated[User, Depends(get_current_user)]
