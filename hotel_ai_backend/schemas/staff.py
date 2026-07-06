from pydantic import BaseModel, Field


class SendCodeRequest(BaseModel):
    phone: str = Field(..., min_length=11, max_length=11, pattern=r"^1[3-9]\d{9}$")


class SendCodeResponse(BaseModel):
    success: bool
    message: str
    phone: str = ""
    code: str = ""


class VerifyCodeRequest(BaseModel):
    phone: str = Field(..., min_length=11, max_length=11)
    code: str = Field(..., min_length=6, max_length=6)


class StaffInfo(BaseModel):
    staff_id: str
    staff_name: str
    username: str
    phone: str
    role: str


class VerifyCodeResponse(BaseModel):
    success: bool
    message: str
    token: str = ""
    staff_id: str = ""
    staff_name: str = ""
    role: str = ""


class LogoutResponse(BaseModel):
    success: bool
    message: str
