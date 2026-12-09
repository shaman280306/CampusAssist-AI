from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.core.dependencies import get_current_user, require_workspace_access, log_audit_event
from backend.db.database import get_db
from backend.db.models import User, Workspace, WorkspaceMember, Document

router = APIRouter(prefix="/workspaces", tags=["Workspaces"])


class WorkspaceCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=160)
    description: str = Field(default="", max_length=1000)


class WorkspaceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = None


@router.get("")
def list_workspaces(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    owned = db.query(Workspace).filter(Workspace.owner_id == current_user.id).all()
    member_links = db.query(WorkspaceMember).filter(WorkspaceMember.user_id == current_user.id).all()
    member_ws_ids = {m.workspace_id for m in member_links} - {w.id for w in owned}
    shared = db.query(Workspace).filter(Workspace.id.in_(member_ws_ids)).all() if member_ws_ids else []

    all_ws = owned + shared
    result = []
    for ws in all_ws:
        doc_count = db.query(Document).filter(Document.workspace_id == ws.id).count()
        result.append(
            {
                "id": ws.id,
                "name": ws.name,
                "description": ws.description,
                "is_default": ws.is_default,
                "is_owner": ws.owner_id == current_user.id,
                "document_count": doc_count,
                "created_at": ws.created_at.isoformat(),
            }
        )
    return {"workspaces": result}


@router.post("", status_code=201)
def create_workspace(
    payload: WorkspaceCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = Workspace(
        owner_id=current_user.id,
        name=payload.name.strip(),
        description=payload.description.strip(),
        is_default=False,
    )
    db.add(ws)
    db.flush()
    db.add(WorkspaceMember(workspace_id=ws.id, user_id=current_user.id, role="owner"))
    db.commit()
    db.refresh(ws)
    log_audit_event(db, current_user.id, "workspace_created", "workspace", ws.id, ws.name)
    return {"id": ws.id, "name": ws.name, "description": ws.description, "is_default": ws.is_default}


@router.patch("/{workspace_id}")
def update_workspace(
    workspace_id: str,
    payload: WorkspaceUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = require_workspace_access(db, workspace_id, current_user, require_write=True)
    if ws.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Only workspace owner can rename or edit workspace settings.")
    if payload.name is not None:
        ws.name = payload.name.strip()
    if payload.description is not None:
        ws.description = payload.description.strip()
    db.commit()
    db.refresh(ws)
    return {"id": ws.id, "name": ws.name, "description": ws.description}


@router.delete("/{workspace_id}")
def delete_workspace(
    workspace_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = require_workspace_access(db, workspace_id, current_user, require_write=True)
    if ws.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Only workspace owner can delete a workspace.")
    if ws.is_default:
        raise HTTPException(status_code=400, detail="Default workspace cannot be deleted.")

    # Clean up vectors & files for documents in this workspace safely
    docs = db.query(Document).filter(Document.workspace_id == ws.id, Document.owner_id == current_user.id).all()
    from backend.services.document_service import delete_document_completely
    for d in docs:
        delete_document_completely(db, d)

    db.delete(ws)
    db.commit()
    log_audit_event(db, current_user.id, "workspace_deleted", "workspace", workspace_id, ws.name)
    return {"message": "Workspace deleted."}
