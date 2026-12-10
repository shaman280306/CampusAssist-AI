import time
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.core.security import decode_token, rate_limiter
from backend.core.config import get_settings
from backend.db.database import get_db
from backend.db.models import User, Workspace, WorkspaceMember, AuditLog, UsageRecord

bearer_scheme = HTTPBearer(auto_error=False)


def set_rls_user_context(db: Session, user_id: str | None) -> None:
    """Propagate authenticated tenant identity to PostgreSQL session for RLS enforcement."""
    if not user_id:
        return
    uid_str = str(user_id)
    db.info["rls_user_id"] = uid_str
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        db.execute(text("SELECT set_config('app.current_user_id', :uid, true)"), {"uid": uid_str})


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Derives authenticated user from verified Bearer JWT; never trusts client-provided user_id."""
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = decode_token(credentials.credentials, expected_type="access")
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token subject.")

    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account inactive or not found.")

    # Propagate authenticated tenant identity to PostgreSQL session for RLS enforcement
    set_rls_user_context(db, user.id)
    return user


def require_roles(*allowed_roles: str):
    """Dependency enforcing RBAC roles server-side."""
    def _checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action.",
            )
        return current_user
    return _checker


def require_workspace_access(
    db: Session,
    workspace_id: str,
    user: User,
    require_write: bool = False,
) -> Workspace:
    """Verifies ownership or explicit workspace membership (prevents IDOR)."""
    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if not ws:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found.")

    if str(ws.owner_id) == str(user.id):
        return ws

    membership = (
        db.query(WorkspaceMember)
        .filter(WorkspaceMember.workspace_id == workspace_id, WorkspaceMember.user_id == user.id)
        .first()
    )
    if not membership:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to this workspace.")
    if require_write and membership.role == "viewer":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Read-only workspace membership.")
    return ws


def check_ai_rate_limit(user: User):
    settings = get_settings()
    if not rate_limiter.check(f"ai:{user.id}", max_requests=settings.MAX_AI_REQUESTS_PER_HOUR, window_seconds=3600):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Hourly AI usage limit reached. Please wait before issuing additional AI requests.",
        )


def log_audit_event(
    db: Session,
    owner_id: str | None,
    event_type: str,
    resource_type: str,
    resource_id: str | None = None,
    detail: str = "",
):
    entry = AuditLog(
        owner_id=owner_id,
        event_type=event_type,
        resource_type=resource_type,
        resource_id=resource_id,
        detail=detail[:1000],
    )
    db.add(entry)
    db.commit()


def record_usage(
    db: Session,
    owner_id: str,
    action_type: str,
    tokens_used: int = 0,
    storage_bytes: int = 0,
    start_time: float | None = None,
):
    set_rls_user_context(db, owner_id)
    latency_ms = int((time.time() - start_time) * 1000) if start_time else 0
    rec = UsageRecord(
        owner_id=str(owner_id),
        action_type=action_type,
        tokens_used=tokens_used,
        storage_bytes=storage_bytes,
        latency_ms=latency_ms,
    )
    db.add(rec)
    db.commit()
