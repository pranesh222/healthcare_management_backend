import datetime
import uuid
from pydantic import BaseModel, ConfigDict, model_validator
from app.models.appointment import AppointmentStatus


class AppointmentBase(BaseModel):
    doctor_id: uuid.UUID
    patient_id: uuid.UUID
    start_time: datetime.datetime
    end_time: datetime.datetime
    status: AppointmentStatus = AppointmentStatus.SCHEDULED


class AppointmentCreate(BaseModel):
    doctor_id: uuid.UUID
    patient_id: uuid.UUID | None = None  # Patient ID can be inferred from auth
    start_time: datetime.datetime
    end_time: datetime.datetime

    @model_validator(mode="after")
    def validate_times(self) -> "AppointmentCreate":
        # Make sure start_time is in the future
        now = datetime.datetime.now(datetime.timezone.utc)
        if self.start_time < now:
            raise ValueError("start_time must be in the future")
        if self.start_time >= self.end_time:
            raise ValueError("start_time must be before end_time")
        return self


class AppointmentUpdate(BaseModel):
    start_time: datetime.datetime | None = None
    end_time: datetime.datetime | None = None
    status: AppointmentStatus | None = None

    @model_validator(mode="after")
    def validate_times(self) -> "AppointmentUpdate":
        if self.start_time and self.end_time and self.start_time >= self.end_time:
            raise ValueError("start_time must be before end_time")
        return self


class AppointmentOut(AppointmentBase):
    id: uuid.UUID
    created_at: datetime.datetime

    model_config = ConfigDict(from_attributes=True)
