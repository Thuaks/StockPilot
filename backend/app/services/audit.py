
import ipaddress
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog


def normalize_ip_address(
    ip_address: str | None,
) -> str | None:
    """Return a valid normalized IP address, or None."""

    if not ip_address:
        return None

    try:
        return str(ipaddress.ip_address(ip_address))
    except ValueError:
        return None


def create_audit_log(
    db: Session,
    user_id: UUID,
    action: str,
    entity_type: str,
    entity_id: UUID,
    business_id: UUID | None = None,
    details: dict[str, Any] | None = None,
    ip_address: str | None = None,
) -> AuditLog:
    """Add an audit record to the current database transaction."""

    audit_log = AuditLog(
        business_id=business_id,
        user_id=user_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details=details,
        ip_address=normalize_ip_address(ip_address),
    )

    db.add(audit_log)
    db.flush()

    return audit_log
