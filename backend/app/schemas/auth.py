"""Auth request/response schemas."""

from pydantic import BaseModel, Field


class RegisterRequest(BaseModel):
    email: str = Field(..., examples=["newcustomer@example.com"])
    password: str = Field(..., min_length=6)
    display_name: str
    phone: str | None = None


class RegisterResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    role: str = "customer"
    email: str
    display_name: str
    message: str = "Demo registration — local JWT; not production auth."


class OtpRequestBody(BaseModel):
    phone: str = Field(..., examples=["+919876543210"])


class OtpRequestResponse(BaseModel):
    message: str
    demo_otp: str | None = None


class OtpVerifyBody(BaseModel):
    phone: str
    otp: str


class OtpVerifyResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    role: str
    email: str
    message: str = "OTP verified (simulated)."