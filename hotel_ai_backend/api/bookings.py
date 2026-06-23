from fastapi import APIRouter, Depends, HTTPException

from schemas.booking import BookingCreate, BatchBookingCreate
from services.booking_service import BookingService
from api.deps import get_booking_service
from core.exceptions import HotelBaseException
from core.lock import room_lock

router = APIRouter(tags=["预订"])


@router.post("/book")
def book_room(body: BookingCreate, svc: BookingService = Depends(get_booking_service)):
    try:
        with room_lock(body.room_number) as acquired:
            if not acquired:
                raise HTTPException(
                    status_code=409,
                    detail=f"{body.room_number} 号房间正在被其他用户操作，请稍后再试。",
                )
            result = svc.create_booking(
                guest_name=body.guest_name,
                guest_phone=body.guest_phone,
                room_number=body.room_number,
                checkin_date=body.checkin_date,
                checkout_date=body.checkout_date,
                special_requests=body.special_requests,
            )
        return {
            "booking_id": result["booking_id"],
            "guest_name": result["guest_name"],
            "room_number": result["room_number"],
            "room_type": result["room_type"],
            "status": result["status"],
        }
    except HotelBaseException as e:
        raise HTTPException(status_code=400, detail=e.message)


@router.post("/book/batch")
def batch_book_rooms(body: BatchBookingCreate, svc: BookingService = Depends(get_booking_service)):
    guests = [g.model_dump() for g in body.guests]
    try:
        results = svc.create_batch_booking(
            guests=guests,
            room_type=body.room_type,
            checkin_date=body.checkin_date,
            checkout_date=body.checkout_date,
            special_requests=body.special_requests,
        )
        return {"success": True, "bookings": results}
    except HotelBaseException as e:
        raise HTTPException(status_code=400, detail={"success": False, "error": e.message, "bookings": []})


@router.get("/bookings")
def list_bookings(svc: BookingService = Depends(get_booking_service)):
    return svc.get_all_bookings()
