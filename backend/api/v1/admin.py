from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.core.dependencies import require_roles, log_audit_event
from backend.db.database import get_db
from backend.db.models import User, Document, DocumentProcessingJob, UsageRecord, AuditLog

router = APIRouter(prefix="/admin", tags=["Administration"])


class RoleUpdateRequest(BaseModel):
    role: str = Field(..., pattern="^(student|researcher|faculty|admin)$")
    is_active: bool | None = None


@router.get("/overview")
def admin_overview(
    admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    """
    Restricted platform operational telemetry.
    Does NOT expose private document contents or user conversation text.
    """
    total_users = db.query(User).count()
    total_docs = db.query(Document).count()
    failed_jobs = db.query(DocumentProcessingJob).filter(DocumentProcessingJob.status == "failed").count()
    total_storage = db.query(func.coalesce(func.sum(Document.file_size), 0)).scalar()
    total_tokens = db.query(func.coalesce(func.sum(UsageRecord.tokens_used), 0)).scalar()

    users = db.query(User).order_by(User.created_at.desc()).limit(50).all()
    recent_logs = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(25).all()

    return {
        "metrics": {
            "total_users": total_users,
            "total_documents": total_docs,
            "failed_jobs": failed_jobs,
            "total_storage_bytes": int(total_storage or 0),
            "total_tokens_used": int(total_tokens or 0),
        },
        "users": [
            {
                "id": u.id,
                "email": u.email,
                "role": u.role,
                "is_active": u.is_active,
                "is_verified": u.is_verified,
                "created_at": u.created_at.isoformat(),
            }
            for u in users
        ],
        "audit_logs": [
            {
                "id": l.id,
                "event_type": l.event_type,
                "resource_type": l.resource_type,
                "created_at": l.created_at.isoformat(),
            }
            for l in recent_logs
        ],
    }


@router.patch("/users/{user_id}/role")
def update_user_role(
    user_id: str,
    payload: RoleUpdateRequest,
    admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    target = db.query(User).filter(User.id == user_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="User not found.")
    target.role = payload.role
    if payload.is_active is not None:
        target.is_active = payload.is_active
    db.commit()
    log_audit_event(db, admin_user.id, "admin_role_updated", "user", target.id, f"Role set to {payload.role}")
    return {"id": target.id, "role": target.role, "is_active": target.is_active}
