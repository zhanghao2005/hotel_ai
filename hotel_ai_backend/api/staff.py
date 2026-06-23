"""员工认证 API"""
import logging
from typing import Optional

from fastapi import APIRouter, Depends, Header, Request

from services.staff_service import StaffService
from schemas.staff import (
    SendCodeRequest, SendCodeResponse,
    VerifyCodeRequest, VerifyCodeResponse,
    StaffInfo, LogoutResponse,
)
from api.deps import get_db_for_auth

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/staff", tags=["员工认证"])


@router.post("/send-code", response_model=SendCodeResponse)
def send_code(body: SendCodeRequest, db=Depends(get_db_for_auth)):
    svc = StaffService(db)
    result = svc.send_code(body.phone)
    return SendCodeResponse(**result)


@router.post("/verify-code", response_model=VerifyCodeResponse)
def verify_code(body: VerifyCodeRequest, request: Request, db=Depends(get_db_for_auth)):
    svc = StaffService(db)
    ip = request.client.host if request.client else ""
    result = svc.verify_code(body.phone, body.code, ip_address=ip)
    return VerifyCodeResponse(**result)


@router.post("/logout", response_model=LogoutResponse)
def logout(authorization: Optional[str] = Header(None), db=Depends(get_db_for_auth)):
    token = ""
    if authorization and authorization.startswith("Bearer "):
        token = authorization[7:]
    svc = StaffService(db)
    result = svc.logout(token)
    return LogoutResponse(**result)


@router.get("/me", response_model=StaffInfo)
def me(authorization: Optional[str] = Header(None), db=Depends(get_db_for_auth)):
    token = ""
    if authorization and authorization.startswith("Bearer "):
        token = authorization[7:]
    svc = StaffService(db)
    result = svc.get_current_staff(token)
    if not result:
        from fastapi import HTTPException
        raise HTTPException(status_code=401, detail="未登录或会话已过期")
    return StaffInfo(**result)
