from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, Request, Response
from sqlmodel import Session, select

from app import approvals
from app.auth import (
    SessionToken,
    approval_expired,
    end_session,
    find_login,
    find_user,
    hash_token,
    is_pending,
    recent_login_count,
    start_session,
    verify_password,
)
from app.db import SessionDep
from app.models import LoginSession, User
from app.schemas import ApprovalDecision, ApprovalRead, ApprovalStatus, LoginBody, LoginPending, UserRead

router = APIRouter(prefix="/auth", tags=["auth"])


def client_ip(request: Request) -> str | None:
    """The first X-Forwarded-For entry (set by Tailscale and nginx), else the direct peer.
    Only shown in the approval email; a client can fake it, so it's never trusted."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None


@router.post("/login", response_model=LoginPending, status_code=202)
def login(body: LoginBody, request: Request, session: SessionDep, response: Response):
    """Check the username (case-insensitive) and password. If right, this device
    waits (202) while the owner gets an email to approve it."""
    user = find_user(session, body.username)
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Wrong username or password")
    if recent_login_count(session) >= approvals.MAX_APPROVAL_EMAILS_PER_HOUR:
        raise HTTPException(status_code=429, detail="Too many logins right now. Try again in an hour.")

    user_agent = request.headers.get("user-agent")
    login, approval_token = start_session(session, user, response, user_agent, client_ip(request))
    try:
        approvals.send_approval_email(
            user.username, approvals.describe_device(user_agent), login.ip_address, approval_token
        )
    except Exception as error:
        # No email means nobody can approve it, so don't leave a dead login behind.
        session.delete(login)
        session.commit()
        raise HTTPException(status_code=503, detail="Couldn't send the approval email. Try again later.") from error
    return LoginPending(username=user.username)


@router.post("/logout", status_code=204)
def logout(session: SessionDep, token: SessionToken = None):
    """Log this device out (or cancel a login waiting for approval). Fine to call when logged out."""
    response = Response(status_code=204)
    end_session(session, token, response)
    return response


@router.get("/me", response_model=UserRead)
def me(session: SessionDep, token: SessionToken = None):
    """The logged-in user. 403 while waiting for approval; 401 if not logged in
    (including a login whose approval link expired)."""
    login = find_login(session, token)
    if login is None or approval_expired(login):
        raise HTTPException(status_code=401, detail="Not logged in")
    if is_pending(login):
        raise HTTPException(status_code=403, detail="Waiting for approval")
    return session.get(User, login.user_id)


# --- The emailed approval link --------------------------------------------------
# These work without a login: the link's random token is the proof. They let the
# owner approve from any browser, including their own phone's very first login.


def find_approval(session: Session, approval_token: str) -> LoginSession:
    login = session.exec(
        select(LoginSession).where(LoginSession.approval_token_hash == hash_token(approval_token))
    ).first()
    if login is None:
        raise HTTPException(status_code=404, detail="This link doesn't work. The login may have been denied.")
    return login


def approval_read(session: Session, login: LoginSession, status: ApprovalStatus | None = None) -> ApprovalRead:
    if status is None:
        if not is_pending(login):
            status = ApprovalStatus.approved
        elif approval_expired(login):
            status = ApprovalStatus.expired
        else:
            status = ApprovalStatus.pending
    return ApprovalRead(
        username=session.get(User, login.user_id).username,
        device=approvals.describe_device(login.user_agent),
        ip_address=login.ip_address,
        requested_at=login.created_at,
        status=status,
    )


@router.get("/approvals/{approval_token}", response_model=ApprovalRead)
def get_approval(approval_token: str, session: SessionDep):
    """Who is asking to log in, from which device, and whether it's still waiting."""
    return approval_read(session, find_approval(session, approval_token))


@router.post("/approvals/{approval_token}", response_model=ApprovalRead)
def decide_approval(approval_token: str, body: ApprovalDecision, session: SessionDep):
    """Approve (the device is logged in) or deny (its login is deleted). Works once."""
    login = find_approval(session, approval_token)
    current = approval_read(session, login)
    if current.status != ApprovalStatus.pending:
        raise HTTPException(status_code=409, detail=f"This login is already {current.status.value}.")

    if body.approve:
        login.approved_at = datetime.now(UTC)
        session.add(login)
        session.commit()
        return approval_read(session, login)
    session.delete(login)
    session.commit()
    return current.model_copy(update={"status": ApprovalStatus.denied})
