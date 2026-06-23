from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from db.session import get_db
from services.guest_service import GuestService
from api.deps import get_current_staff

router = APIRouter(prefix="/guests", tags=["宾客"])


@router.get("")
def list_guests(db: Session = Depends(get_db), _staff: dict = Depends(get_current_staff)):
    svc = GuestService(db)
    return svc.get_all()
