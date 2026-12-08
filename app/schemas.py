
import string

from pydantic import (
    BaseModel,
    EmailStr,
    Field,
    ConfigDict,
    field_validator
)


class UserRegister(BaseModel):
    username: str = Field(
        min_length=3,
        max_length=30
    )

    email: EmailStr



    @field_validator("email")
    @classmethod
    def validate_gmail(cls, email: EmailStr):
        if not str(email).lower().endswith("@gmail.com"):
            raise ValueError("Only Gmail addresses are allowed")
        return email

    password: str = Field(
        min_length=8,
        max_length=30
    )

    @field_validator("password")
    @classmethod
    def validate_password(cls, password: str):

        if any(char.isspace() for char in password):
            raise ValueError("Password must not contain spaces")

        if not any('a' <= char <= 'z' for char in password):
            raise ValueError("Password must contain a lowercase letter")

        if not any('A' <= char <= 'Z' for char in password):
            raise ValueError("Password must contain an uppercase letter")

        if not any(char.isdigit() for char in password):
            raise ValueError("Password must contain a number")

        if not any(char in string.punctuation for char in password):
            raise ValueError("Password must contain a special character")

        return password


class UserResponse(BaseModel):
    id: int
    username: str
    email: EmailStr
    is_verified: bool

    model_config = ConfigDict(from_attributes=True)


class ResendVerificationRequest(BaseModel):
    email: EmailStr


class EmailVerificationRequest(BaseModel):
    email: EmailStr
    code: str = Field(
        min_length=6,
        max_length=6,
        pattern=r"^[0-9]{6}$"
    )
class UserLogin(BaseModel):
    identifier: str
    password: str

class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordResetVerify(BaseModel):
    email: EmailStr
    code: str = Field(
        min_length=6,
        max_length=6,
        pattern=r"^[0-9]{6}$"
    )

class PasswordResetConfirm(BaseModel):
    email: EmailStr
    code: str = Field(min_length=6, max_length=6, pattern=r"^[0-9]{6}$" )

    new_password: str = Field(
        min_length=8,
        max_length=30
    )

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, password: str):

        if any(char.isspace() for char in password):
            raise ValueError("Password must not contain spaces")

        if not any('a' <= char <= 'z' for char in password):
            raise ValueError("Password must contain a lowercase letter")

        if not any('A' <= char <= 'Z' for char in password):
            raise ValueError("Password must contain an uppercase letter")

        if not any(char.isdigit() for char in password):
            raise ValueError("Password must contain a number")

        if not any(char in string.punctuation for char in password):
            raise ValueError("Password must contain a special character")

        return password


# ---------------------------------------------------------------------------
# BLINK hardware: My Room + Smart Monitor
# ---------------------------------------------------------------------------
from datetime import datetime
from typing import Literal, Optional

from pydantic import model_validator

# Reference ranges used ONLY to flag a reading as outside the usual range.
# These are not a diagnosis. Clinical interpretation belongs to a doctor.
TEMP_NORMAL_MIN = 36.0
TEMP_NORMAL_MAX = 37.5
HR_NORMAL_MIN = 60
HR_NORMAL_MAX = 100


def flag_temperature(value: Optional[float]) -> Optional[str]:
    if value is None:
        return None
    if value < TEMP_NORMAL_MIN:
        return "low"
    if value > TEMP_NORMAL_MAX:
        return "high"
    return "normal"


def flag_heart_rate(value: Optional[int]) -> Optional[str]:
    if value is None:
        return None
    if value < HR_NORMAL_MIN:
        return "low"
    if value > HR_NORMAL_MAX:
        return "high"
    return "normal"


RoomDeviceType = Literal["fan", "light", "door"]
RoomAction = Literal["on", "off", "open", "close", "toggle"]
RoomSource = Literal["eye", "manual", "caregiver"]


class RoomCommandCreate(BaseModel):
    device: RoomDeviceType
    action: RoomAction
    source: RoomSource = "eye"


class RoomDeviceResponse(BaseModel):
    device: str
    state: str
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class RoomStateResponse(BaseModel):
    devices: list[RoomDeviceResponse]


class RoomCommandResponse(BaseModel):
    id: int
    device: str
    action: str
    source: str
    state_after: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class VitalReadingCreate(BaseModel):
    temperature_c: Optional[float] = Field(default=None, ge=30.0, le=45.0)
    heart_rate_bpm: Optional[int] = Field(default=None, ge=30, le=220)
    recorded_at: Optional[datetime] = None
    source: str = Field(default="sensor", max_length=50)

    @model_validator(mode="after")
    def at_least_one_value(self):
        if self.temperature_c is None and self.heart_rate_bpm is None:
            raise ValueError(
                "Send at least one of temperature_c or heart_rate_bpm"
            )
        return self


class VitalReadingResponse(BaseModel):
    id: int
    temperature_c: Optional[float] = None
    heart_rate_bpm: Optional[int] = None
    temperature_flag: Optional[str] = None
    heart_rate_flag: Optional[str] = None
    source: str
    recorded_at: datetime
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class VitalSummaryResponse(BaseModel):
    latest: Optional[VitalReadingResponse] = None
    total_readings: int
    abnormal_last_24h: int


class RefreshTokenRequest(BaseModel):
    refresh_token: str