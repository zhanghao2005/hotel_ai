from uuid import UUID

from sqlalchemy.orm import Session

from models.models import AuditLog


class AuditLogRepository:
    def __init__(self, db: Session):
        self.db = db

    def create(self, staff_id: str, staff_name: str, action: str,
               target_type: str = "", target_id: str = "",
               detail: dict | None = None, status: str = "success",
               ip_address: str = "") -> AuditLog:
        log = AuditLog(
            id=None,
            staff_id=UUID(staff_id),
            staff_name=staff_name,
            action=action,
            target_type=target_type,
            target_id=target_id,
            detail=detail or {},
            status=status,
            ip_address=ip_address,
        )
        self.db.add(log)
        self.db.flush()
        return log

    def list_logs(self, page: int = 1, page_size: int = 20,
                  staff_id: str | None = None, action: str | None = None) -> tuple[list, int]:
        q = self.db.query(AuditLog)
        if staff_id:
            q = q.filter(AuditLog.staff_id == UUID(staff_id))
        if action:
            q = q.filter(AuditLog.action == action)
        total = q.count()
        logs = q.order_by(AuditLog.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
        return logs, total

    def get_by_id(self, log_id: str) -> AuditLog | None:
        return self.db.query(AuditLog).filter(AuditLog.id == UUID(log_id)).first()
