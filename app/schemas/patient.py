import datetime
import uuid
from pydantic import BaseModel, ConfigDict, Field


class PatientBase(BaseModel):
    date_of_birth: datetime.date
    phone_number: str = Field(..., max_length=50)


class PatientCreate(PatientBase):
    pass


class PatientUpdate(BaseModel):
    date_of_birth: datetime.date | None = None
    phone_number: str | None = Field(None, max_length=50)


class PatientOut(PatientBase):
    id: uuid.UUID

    model_config = ConfigDict(from_attributes=True)
