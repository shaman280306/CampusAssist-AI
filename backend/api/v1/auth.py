import secrets
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.core.security import (
    hash_password,
    verify_password,
    create_access_token,
    create_refresh_token,
    decode_token,
    rate_limiter,
)
from backend.core.dependencies import get_current_user, log_audit_event, set_rls_user_context
from backend.core.config import get_settings
from backend.db.database import get_db
from backend.db.models import User, Profile, Workspace, WorkspaceMember
from backend.services.storage_service import storage_service
from backend.services.vector_service import vector_service

router = APIRouter(prefix="/auth", tags=["Authentication & Users"])


class SignUpRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str = Field(default="", max_length=150)


class SignInRequest(BaseModel):
    email: str
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class VerifyEmailRequest(BaseModel):
    token: str


class ForgotPasswordRequest(BaseModel):
    email: str


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str = Field(..., min_length=8, max_length=128)


class ProfileUpdateRequest(BaseModel):
    full_name: str | None = None
    institution: str | None = None
    course_program: str | None = None
    department: str | None = None
    academic_level: str | None = None
    areas_of_interest: list[str] | None = None
    learning_style: str | None = None
    timezone: str | None = None
    theme: str | None = None
    onboarded: bool | None = None


def _serialize_user(user: User, profile: Profile | None) -> dict:
    return {
        "id": str(user.id),
        "email": user.email,
        "role": user.role,
        "is_verified": user.is_verified,
        "created_at": user.created_at.isoformat(),
        "profile": {
            "full_name": profile.full_name if profile else "",
            "institution": profile.institution if profile else "",
            "course_program": profile.course_program if profile else "",
            "department": profile.department if profile else "",
            "academic_level": profile.academic_level if profile else "",
            "areas_of_interest": profile.areas_of_interest if profile else [],
            "learning_style": profile.learning_style if profile else "balanced",
            "timezone": profile.timezone if profile else "UTC",
            "theme": profile.theme if profile else "dark",
            "onboarded": profile.onboarded if profile else False,
        },
    }


@router.post("/signup", status_code=status.HTTP_201_CREATED)
def signup(payload: SignUpRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        raise HTTPException(status_code=400, detail="Please enter a valid email address.")

    if not rate_limiter.check(f"signup:{email}", max_requests=10, window_seconds=3600):
        raise HTTPException(status_code=429, detail="Too many registration attempts.")

    existing = db.query(User).filter(User.email == email).first()
    if existing:
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    verif_token = secrets.token_urlsafe(32)
    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        role="student",  # Always assign least-privilege role on self-registration
        is_verified=False,
        verification_token=verif_token,
    )
    db.add(user)
    db.flush()
    set_rls_user_context(db, user.id)

    profile = Profile(user_id=user.id, full_name=payload.full_name.strip())
    db.add(profile)

    # Create private default workspace
    default_ws = Workspace(
        owner_id=user.id,
        name="My Academic Workspace",
        description="Private default academic intelligence workspace.",
        is_default=True,
    )
    db.add(default_ws)
    db.flush()
    db.add(WorkspaceMember(workspace_id=default_ws.id, user_id=user.id, role="owner"))

    user_id_str = str(user.id)
    ws_id_str = str(default_ws.id)
    db.commit()
    set_rls_user_context(db, user_id_str)
    db.refresh(user)
    db.refresh(profile)
    user_payload = _serialize_user(user, profile)
    user_role = user.role
    user_email = user.email

    log_audit_event(db, user_id_str, "user_registered", "user", user_id_str, f"Registered {email}")

    settings = get_settings()
    resp = {
        "user": user_payload,
        "default_workspace_id": ws_id_str,
        "access_token": create_access_token(user_id_str, user_role, user_email),
        "refresh_token": create_refresh_token(user_id_str),
        "token_type": "bearer",
    }
    # In local dev without SMTP, expose verification token strictly for dev verification workflow
    if settings.APP_ENV != "production":
        resp["dev_verification_token"] = verif_token
    return resp


@router.post("/signin")
def signin(payload: SignInRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    if not rate_limiter.check(f"signin:{email}", max_requests=25, window_seconds=900):
        raise HTTPException(status_code=429, detail="Too many sign-in attempts. Please wait a few minutes.")

    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is deactivated.")

    set_rls_user_context(db, user.id)
    profile = db.query(Profile).filter(Profile.user_id == str(user.id)).first()
    user_id_str = str(user.id)
    user_role = user.role
    user_email = user.email
    user_payload = _serialize_user(user, profile)
    log_audit_event(db, user_id_str, "user_signin", "user", user_id_str, "Successful sign-in")

    return {
        "user": user_payload,
        "access_token": create_access_token(user_id_str, user_role, user_email),
        "refresh_token": create_refresh_token(user_id_str),
        "token_type": "bearer",
    }


@router.post("/refresh")
def refresh_session(payload: RefreshRequest, db: Session = Depends(get_db)):
    try:
        decoded = decode_token(payload.refresh_token, expected_type="refresh")
    except ValueError as exc:
        raise HTTPException(status_code=401, detail=str(exc))

    user = db.query(User).filter(User.id == decoded["sub"]).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="Account unavailable.")

    return {
        "access_token": create_access_token(user.id, user.role, user.email),
        "refresh_token": create_refresh_token(user.id),
        "token_type": "bearer",
    }


@router.post("/verify-email")
def verify_email(payload: VerifyEmailRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.verification_token == payload.token).first()
    if not user:
        raise HTTPException(status_code=400, detail="Invalid or expired verification token.")
    user.is_verified = True
    user.verification_token = None
    db.commit()
    log_audit_event(db, user.id, "email_verified", "user", user.id, "Email verified")
    return {"message": "Email verified successfully.", "is_verified": True}


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    settings = get_settings()
    response = {"message": "If an account exists for that email, recovery instructions have been generated."}
    if user:
        token = secrets.token_urlsafe(32)
        user.reset_token = token
        user.reset_token_expires_at = datetime.now(timezone.utc) + timedelta(minutes=30)
        db.commit()
        log_audit_event(db, user.id, "password_reset_requested", "user", user.id, "Reset token created")
        if settings.APP_ENV != "production":
            response["dev_reset_token"] = token
    return response


@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.reset_token == payload.token).first()
    if not user or not user.reset_token_expires_at:
        raise HTTPException(status_code=400, detail="Invalid password reset token.")
    exp = user.reset_token_expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if datetime.now(timezone.utc) > exp:
        raise HTTPException(status_code=400, detail="Password reset token has expired.")

    user.password_hash = hash_password(payload.new_password)
    user.reset_token = None
    user.reset_token_expires_at = None
    db.commit()
    log_audit_event(db, user.id, "password_reset_completed", "user", user.id, "Password updated")
    return {"message": "Password updated successfully."}


@router.get("/me")
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = db.query(Profile).filter(Profile.user_id == current_user.id).first()
    return _serialize_user(current_user, profile)


@router.patch("/me/profile")
def update_profile(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.query(Profile).filter(Profile.user_id == current_user.id).first()
    if not profile:
        profile = Profile(user_id=current_user.id)
        db.add(profile)

    # Explicitly only allow safe profile attributes (never role or is_verified)
    for field in [
        "full_name",
        "institution",
        "course_program",
        "department",
        "academic_level",
        "areas_of_interest",
        "learning_style",
        "timezone",
        "theme",
        "onboarded",
    ]:
        val = getattr(payload, field)
        if val is not None:
            setattr(profile, field, val)

    db.commit()
    set_rls_user_context(db, current_user.id)
    db.refresh(profile)
    return _serialize_user(current_user, profile)


@router.get("/me/export")
def export_my_data(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Privacy data export returning the user's own stored metadata and notes."""
    from backend.db.models import Document, Conversation, StudyNote, Task, AcademicEvent

    profile = db.query(Profile).filter(Profile.user_id == current_user.id).first()
    workspaces = db.query(Workspace).filter(Workspace.owner_id == current_user.id).all()
    documents = db.query(Document).filter(Document.owner_id == current_user.id).all()
    conversations = db.query(Conversation).filter(Conversation.owner_id == current_user.id).all()
    notes = db.query(StudyNote).filter(StudyNote.owner_id == current_user.id).all()
    tasks = db.query(Task).filter(Task.owner_id == current_user.id).all()
    events = db.query(AcademicEvent).filter(AcademicEvent.owner_id == current_user.id).all()

    return {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "account": _serialize_user(current_user, profile),
        "workspaces": [{"id": w.id, "name": w.name, "description": w.description} for w in workspaces],
        "documents": [{"id": d.id, "filename": d.filename, "pages": d.page_count, "status": d.status} for d in documents],
        "conversations": [{"id": c.id, "title": c.title} for c in conversations],
        "notes": [{"id": n.id, "title": n.title, "content": n.content} for n in notes],
        "tasks": [{"id": t.id, "topic": t.topic, "completed": t.completed} for t in tasks],
        "academic_events": [{"id": e.id, "title": e.title, "event_date": e.event_date, "status": e.status} for e in events],
    }


@router.delete("/me")
def delete_my_account(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Complete account deletion with vector, private storage, and cascading DB cleanup."""
    user_id = current_user.id
    vector_service.delete_user_vectors(user_id)
    storage_service.delete_user_directory(user_id)
    db.delete(current_user)
    db.commit()
    return {"message": "Account, stored files, vectors, and academic records permanently deleted."}
