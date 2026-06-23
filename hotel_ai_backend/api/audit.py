"""操作审计日志 API"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from db.session import get_db
from services.audit_service import AuditService
from api.deps import get_current_staff

router = APIRouter(prefix="/audit", tags=["操作审计"])


@router.get("")
def list_audit_logs(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    staff_id: str | None = Query(None),
    action: str | None = Query(None),
    db: Session = Depends(get_db),
    _staff: dict = Depends(get_current_staff),
):
    svc = AuditService(db)
    return svc.list_logs(page=page, page_size=page_size, staff_id=staff_id, action=action)


@router.get("/{log_id}")
def get_audit_log(log_id: str, db: Session = Depends(get_db), _staff: dict = Depends(get_current_staff)):
    from fastapi import HTTPException
    svc = AuditService(db)
    log = svc.get_log(log_id)
    if not log:
        raise HTTPException(status_code=404, detail="审计日志不存在")
    return log
