from fastapi import APIRouter, Depends, HTTPException

from schemas.checkin import (
    CheckinRequest, CheckoutRequest,
    BatchCheckinRequest, BatchCheckoutRequest,
)
from services.checkin_service import CheckinService
from services.checkout_service import CheckoutService
from api.deps import get_checkin_service, get_checkout_service
from core.exceptions import HotelBaseException
from core.lock import room_lock

router = APIRouter(tags=["入住/退房"])


@router.post("/checkin")
def checkin(body: CheckinRequest, svc: CheckinService = Depends(get_checkin_service)):
    try:
        lock_key = body.room_number or (body.guest_name or "unknown")
        with room_lock(lock_key) as acquired:
            if not acquired:
                raise HTTPException(status_code=409, detail="该操作正在进行中，请稍后再试。")
            result = svc.checkin(
                booking_id=body.booking_id,
                guest_name=body.guest_name,
                guest_phone=body.guest_phone,
                room_number=body.room_number,
                id_document_type=body.id_document_type or "id_card",
                id_document_number=body.id_document_number,
                guest_count=body.guest_count or 1,
            )
        return {
            "checkin_id": result["checkin_id"],
            "guest_name": result["guest_name"],
            "room_number": result["room_number"],
            "room_type": result["room_type"],
            "status": result["status"],
        }
    except HotelBaseException as e:
        raise HTTPException(status_code=400, detail=e.message)


@router.post("/checkin/batch")
def batch_checkin(body: BatchCheckinRequest, svc: CheckinService = Depends(get_checkin_service)):
    guests = [g.model_dump() for g in body.guests]
    try:
        results = svc.batch_checkin(
            guests=guests,
            room_numbers=body.room_numbers,
            id_document_type=body.id_document_type,
        )
        return {"success": True, "checkins": results}
    except HotelBaseException as e:
        raise HTTPException(status_code=400, detail={"success": False, "error": e.message, "checkins": []})


@router.post("/checkout")
def checkout(body: CheckoutRequest, svc: CheckoutService = Depends(get_checkout_service)):
    try:
        lock_key = body.room_number or (body.guest_name or "unknown")
        with room_lock(lock_key) as acquired:
            if not acquired:
                raise HTTPException(status_code=409, detail="该操作正在进行中，请稍后再试。")
            result = svc.checkout(
                booking_id=body.booking_id,
                guest_name=body.guest_name,
                room_number=body.room_number,
                payment_method=body.payment_method,
                amount=body.amount,
            )
        return {
            "checkout_id": result["checkout_id"],
            "guest_name": result["guest_name"],
            "room_number": result["room_number"],
            "room_type": result["room_type"],
            "status": result["status"],
        }
    except HotelBaseException as e:
        raise HTTPException(status_code=400, detail=e.message)


@router.post("/checkout/batch")
def batch_checkout(body: BatchCheckoutRequest, svc: CheckoutService = Depends(get_checkout_service)):
    try:
        results = svc.batch_checkout(
            guest_names=body.guest_names,
            room_numbers=body.room_numbers,
            payment_method=body.payment_method,
        )
        return {"success": True, "checkouts": results}
    except HotelBaseException as e:
        raise HTTPException(status_code=400, detail={"success": False, "error": e.message, "checkouts": []})
