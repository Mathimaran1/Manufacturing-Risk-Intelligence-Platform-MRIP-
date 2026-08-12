# ==============================================================================
# MRIP - Audit Log Service
# Purpose: Records real system actions server-side so the audit trail is
#          durable and consistent regardless of who or what triggered the
#          action (UI click, API call, admin script) — not a per-browser
#          localStorage log that only sees actions clicked through one tab.
# ==============================================================================

import re
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models import AuditLog

_ID_PATTERN = re.compile(r"^LOG(\d+)$")


def _next_audit_id(db: Session) -> str:
    """Sequential LOG0001, LOG0002, ... — matches the PO0001/SO0001 style
    used everywhere else in the app, instead of a random hex suffix.
    Accounts for IDs already added to this session but not yet committed,
    so multiple log_audit_event() calls in one request never collide."""
    existing = list(db.scalars(select(AuditLog.audit_id)))
    pending = [obj.audit_id for obj in db.new if isinstance(obj, AuditLog) and obj.audit_id]
    numbers = [
        int(m.group(1))
        for val in existing + pending
        if val and (m := _ID_PATTERN.match(val))
    ]
    return f"LOG{(max(numbers) + 1) if numbers else 1:04d}"


def log_audit_event(
    db: Session,
    category: str,
    action: str,
    performed_by: str,
    details: str,
    severity: str = "Info"
) -> AuditLog:
    """Adds an audit log row to the current session. Caller commits as part
    of its own transaction, so the log entry only persists if the action
    it describes actually succeeded."""
    entry = AuditLog(
        audit_id=_next_audit_id(db),
        category=category,
        action=action,
        performed_by=performed_by,
        details=details[:1000],
        severity=severity
    )
    db.add(entry)
    return entry
