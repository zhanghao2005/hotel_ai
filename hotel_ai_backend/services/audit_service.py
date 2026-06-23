"""操作审计日志服务"""
import logging
from datetime import datetime, timezone, timedelta

from sqlalchemy.orm import Session

from crud.audit_log import AuditLogRepository

logger = logging.getLogger(__name__)

# 上海时区 (UTC+8)
_SHANGHAI_TZ = timezone(timedelta(hours=8))


def _format_time(dt: datetime | None) -> str:
    """将 UTC 时间转为上海时间字符串 (YYYY-MM-DD HH:mm:ss)。"""
    if dt is None:
        return ""
    if dt.tzinfo is None:
        # 数据库存储的是 naive UTC，加 UTC 时区后转上海
        dt = dt.replace(tzinfo=timezone.utc)
    local = dt.astimezone(_SHANGHAI_TZ)
    return local.strftime("%Y-%m-%d %H:%M:%S")


class AuditService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = AuditLogRepository(db)

    def log(self, staff_id: str, staff_name: str, action: str,
            target_type: str = "", target_id: str = "",
            detail: dict | None = None, status: str = "success",
            ip_address: str = "") -> dict:
        log = self.repo.create(
            staff_id=staff_id, staff_name=staff_name, action=action,
            target_type=target_type, target_id=target_id,
            detail=detail, status=status, ip_address=ip_address,
        )
        self.db.commit()
        logger.info("审计日志: staff=%s action=%s target=%s status=%s",
                    staff_name, action, target_type, status)
        return {
            "id": str(log.id),
            "staff_name": log.staff_name,
            "action": log.action,
            "status": log.status,
            "created_at": _format_time(log.created_at),
        }

    def list_logs(self, page: int = 1, page_size: int = 20,
                  staff_id: str | None = None, action: str | None = None) -> dict:
        logs, total = self.repo.list_logs(page, page_size, staff_id, action)
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "items": [
                {
                    "id": str(l.id),
                    "staff_id": str(l.staff_id),
                    "staff_name": l.staff_name,
                    "action": l.action,
                    "target_type": l.target_type,
                    "target_id": l.target_id,
                    "detail": l.detail,
                    "status": l.status,
                    "ip_address": l.ip_address,
                    "created_at": _format_time(l.created_at),
                }
                for l in logs
            ],
        }

    def get_log(self, log_id: str) -> dict | None:
        log = self.repo.get_by_id(log_id)
        if not log:
            return None
        return {
            "id": str(log.id),
            "staff_id": str(log.staff_id),
            "staff_name": log.staff_name,
            "action": log.action,
            "target_type": log.target_type,
            "target_id": log.target_id,
            "detail": log.detail,
            "status": log.status,
            "ip_address": log.ip_address,
            "created_at": _format_time(log.created_at),
        }
