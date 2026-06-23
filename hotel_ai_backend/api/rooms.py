from fastapi import APIRouter, Depends, HTTPException

from services.room_service import RoomService
from api.deps import get_room_service, get_current_staff
from core.exceptions import RoomNotFoundError

router = APIRouter(prefix="/rooms", tags=["房间"])


@router.get("")
def list_rooms(svc: RoomService = Depends(get_room_service)):
    return svc.get_all()


@router.get("/{room_number}/bookings")
def get_room_bookings(
    room_number: str,
    svc: RoomService = Depends(get_room_service),
    staff: dict = Depends(get_current_staff),
):
    """获取指定房间的所有预订记录（含历史）。"""
    try:
        bookings = svc.get_room_bookings(room_number)
        return {"room_number": room_number, "bookings": bookings, "total": len(bookings)}
    except RoomNotFoundError as e:
        raise HTTPException(status_code=404, detail=e.message)


@router.get("/{room_number}")
def get_room_detail(
    room_number: str,
    svc: RoomService = Depends(get_room_service),
    staff: dict = Depends(get_current_staff),
):
    """获取房间详情，包含当前活跃预订/入住宾客信息。"""
    try:
        return svc.get_room_detail(room_number)
    except RoomNotFoundError as e:
        raise HTTPException(status_code=404, detail=e.message)
