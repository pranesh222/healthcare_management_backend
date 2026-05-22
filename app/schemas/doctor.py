import uuid
from pydantic import BaseModel, ConfigDict, Field


class DoctorBase(BaseModel):
    specialty: str = Field(..., max_length=255)
    license_number: str = Field(..., max_length=100)


class DoctorCreate(DoctorBase):
    pass


class DoctorUpdate(BaseModel):
    specialty: str | None = Field(None, max_length=255)
    license_number: str | None = Field(None, max_length=100)


class DoctorOut(DoctorBase):
    id: uuid.UUID

    model_config = ConfigDict(from_attributes=True)
