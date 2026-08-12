# ==============================================================================
# MRIP - Audit Logs Router
# Purpose: Read access to the real, backend-persisted system audit trail.
# ==============================================================================

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.database import get_db
from app.models import AuditLog
from app.schemas.audit import AuditLogResponse
from app.services.auth import get_current_user

router = APIRouter()


@router.get("/", response_model=list[AuditLogResponse])
def get_audit_logs(db: Session = Depends(get_db), _=Depends(get_current_user)):
    """Fetch all audit log entries, newest first."""
    return db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc())).all()
