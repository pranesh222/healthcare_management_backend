import datetime
import uuid
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from app.models.user import UserRole
from app.schemas.doctor import DoctorCreate, DoctorOut
from app.schemas.patient import PatientCreate, PatientOut


class UserBase(BaseModel):
    email: EmailStr
    role: UserRole = UserRole.PATIENT
    is_active: bool = True


class UserCreate(UserBase):
    password: str = Field(..., min_length=6)
    doctor_profile: DoctorCreate | None = None
    patient_profile: PatientCreate | None = None


class UserUpdate(BaseModel):
    email: EmailStr | None = None
    role: UserRole | None = None
    is_active: bool | None = None
    password: str | None = Field(None, min_length=6)


class UserOut(UserBase):
    id: uuid.UUID
    created_at: datetime.datetime
    updated_at: datetime.datetime

    doctor_profile: DoctorOut | None = None
    patient_profile: PatientOut | None = None

    model_config = ConfigDict(from_attributes=True)
