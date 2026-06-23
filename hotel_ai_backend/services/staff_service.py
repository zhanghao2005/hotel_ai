"""员工认证服务"""
import logging
from datetime import datetime

from sqlalchemy.orm import Session

from models.models import Staff, VerificationCode, StaffSession
from core.security import (
    generate_verification_code,
    generate_session_token,
    hash_token,
    get_verification_code_expiry,
    get_session_expiry,
)

logger = logging.getLogger(__name__)


class StaffService:
    def __init__(self, db: Session):
        self.db = db

    def send_code(self, phone: str) -> dict:
        """发送验证码到手机号。开发环境打印到控制台。"""
        staff = self.db.query(Staff).filter(Staff.phone == phone, Staff.is_active == True).first()
        if not staff:
            return {"success": False, "message": "该手机号未绑定员工账号"}

        code = generate_verification_code()
        expiry = get_verification_code_expiry()

        vc = VerificationCode(
            id=None, phone=phone, code=code, purpose="login",
            is_used=False, expires_at=expiry,
        )
        self.db.add(vc)
        self.db.commit()

        # 开发环境：打印验证码到控制台
        logger.info("=" * 50)
        logger.info("验证码: %s → %s (有效期至 %s)", phone, code, expiry.strftime("%H:%M:%S"))
        logger.info("=" * 50)

        return {"success": True, "message": "验证码已发送", "phone": phone}

    def verify_code(self, phone: str, code: str, ip_address: str = "") -> dict:
        """校验验证码并创建会话。"""
        # 查找最新未使用的验证码
        vc = (
            self.db.query(VerificationCode)
            .filter(
                VerificationCode.phone == phone,
                VerificationCode.code == code,
                VerificationCode.purpose == "login",
                VerificationCode.is_used == False,
                VerificationCode.expires_at > datetime.utcnow(),
            )
            .order_by(VerificationCode.created_at.desc())
            .first()
        )
        if not vc:
            return {"success": False, "message": "验证码无效或已过期"}

        # 标记验证码已使用
        vc.is_used = True

        # 查找员工
        staff = self.db.query(Staff).filter(Staff.phone == phone, Staff.is_active == True).first()
        if not staff:
            return {"success": False, "message": "员工账号不存在或已禁用"}

        # 创建会话
        token = generate_session_token()
        session = StaffSession(
            id=None,
            staff_id=staff.id,
            token=hash_token(token),
            is_active=True,
            expires_at=get_session_expiry(),
        )
        self.db.add(session)
        self.db.commit()

        logger.info("员工登录成功: %s (%s) ip=%s", staff.full_name, staff.phone, ip_address)

        return {
            "success": True,
            "message": "登录成功",
            "token": token,
            "staff_id": str(staff.id),
            "staff_name": staff.full_name,
            "role": staff.role,
        }

    def logout(self, token: str) -> dict:
        """登出：停用会话。"""
        token_hash = hash_token(token)
        session = (
            self.db.query(StaffSession)
            .filter(StaffSession.token == token_hash, StaffSession.is_active == True)
            .first()
        )
        if session:
            session.is_active = False
            self.db.commit()
        return {"success": True, "message": "已登出"}

    def get_current_staff(self, token: str) -> dict | None:
        """根据 token 获取当前员工信息。"""
        token_hash = hash_token(token)
        session = (
            self.db.query(StaffSession)
            .filter(
                StaffSession.token == token_hash,
                StaffSession.is_active == True,
                StaffSession.expires_at > datetime.utcnow(),
            )
            .first()
        )
        if not session:
            return None

        staff = session.staff
        if not staff or not staff.is_active:
            return None

        return {
            "staff_id": str(staff.id),
            "staff_name": staff.full_name,
            "username": staff.username,
            "phone": staff.phone,
            "role": staff.role,
        }
