import datetime
import uuid
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.appointment import Appointment, AppointmentStatus


async def has_appointment_conflict(
    db: AsyncSession,
    doctor_id: uuid.UUID,
    patient_id: uuid.UUID,
    start_time: datetime.datetime,
    end_time: datetime.datetime,
    exclude_appointment_id: uuid.UUID | None = None,
) -> tuple[bool, str | None]:
    """
    Checks if there is an overlapping appointment for the given doctor or patient.
    Returns (True, error_message) if there is a conflict, otherwise (False, None).
    """
    # Overlap logic: A overlaps with B if (A.start < B.end) AND (A.end > B.start)

    # 1. Check Doctor conflicts
    doc_query = select(Appointment).where(
        and_(
            Appointment.doctor_id == doctor_id,
            Appointment.status != AppointmentStatus.CANCELLED,
            Appointment.start_time < end_time,
            Appointment.end_time > start_time,
        )
    )
    if exclude_appointment_id:
        doc_query = doc_query.where(Appointment.id != exclude_appointment_id)

    doc_result = await db.execute(doc_query)
    if doc_result.scalars().first() is not None:
        return True, "The doctor has an overlapping appointment during this time."

    # 2. Check Patient conflicts
    pat_query = select(Appointment).where(
        and_(
            Appointment.patient_id == patient_id,
            Appointment.status != AppointmentStatus.CANCELLED,
            Appointment.start_time < end_time,
            Appointment.end_time > start_time,
        )
    )
    if exclude_appointment_id:
        pat_query = pat_query.where(Appointment.id != exclude_appointment_id)

    pat_result = await db.execute(pat_query)
    if pat_result.scalars().first() is not None:
        return True, "The patient has an overlapping appointment during this time."

    return False, None
