import uuid
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession
from app.api import deps
from app.models.appointment import Appointment, AppointmentStatus
from app.models.user import User, UserRole
from app.models.doctor import Doctor
from app.models.patient import Patient
from app.schemas.appointment import AppointmentCreate, AppointmentOut, AppointmentUpdate
from app.services.appointment import has_appointment_conflict

router = APIRouter()


@router.post("/", response_model=AppointmentOut, status_code=status.HTTP_201_CREATED)
async def create_appointment(
    appointment_in: AppointmentCreate,
    db: AsyncSession = Depends(deps.get_db),
    current_user: User = Depends(deps.get_current_active_user),
) -> Any:
    # 1. Resolve Patient ID
    patient_id = appointment_in.patient_id
    if current_user.role == UserRole.PATIENT:
        # Patients can only book for themselves
        patient_id = current_user.id
    elif not patient_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="patient_id is required for admin or doctor scheduling.",
        )

    # 2. Verify Doctor exists
    doc_stmt = select(Doctor).where(Doctor.id == appointment_in.doctor_id)
    doc_res = await db.execute(doc_stmt)
    if not doc_res.scalars().first():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Doctor profile not found.",
        )

    # 3. Verify Patient exists
    pat_stmt = select(Patient).where(Patient.id == patient_id)
    pat_res = await db.execute(pat_stmt)
    if not pat_res.scalars().first():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient profile not found.",
        )

    # 4. Check for scheduling conflicts
    has_conflict, error_msg = await has_appointment_conflict(
        db=db,
        doctor_id=appointment_in.doctor_id,
        patient_id=patient_id,
        start_time=appointment_in.start_time,
        end_time=appointment_in.end_time,
    )
    if has_conflict:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=error_msg,
        )

    # 5. Create Appointment
    db_appointment = Appointment(
        doctor_id=appointment_in.doctor_id,
        patient_id=patient_id,
        start_time=appointment_in.start_time,
        end_time=appointment_in.end_time,
        status=AppointmentStatus.SCHEDULED,
    )
    db.add(db_appointment)
    await db.commit()
    await db.refresh(db_appointment)
    return db_appointment


@router.get("/", response_model=list[AppointmentOut])
async def list_appointments(
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(deps.get_db),
    current_user: User = Depends(deps.get_current_active_user),
) -> Any:
    # Build query depending on role
    stmt = select(Appointment)
    
    if current_user.role == UserRole.PATIENT:
        stmt = stmt.where(Appointment.patient_id == current_user.id)
    elif current_user.role == UserRole.DOCTOR:
        stmt = stmt.where(Appointment.doctor_id == current_user.id)
    # Admin sees all
    
    stmt = stmt.offset(skip).limit(limit)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.get("/{appointment_id}", response_model=AppointmentOut)
async def get_appointment(
    appointment_id: uuid.UUID,
    db: AsyncSession = Depends(deps.get_db),
    current_user: User = Depends(deps.get_current_active_user),
) -> Any:
    stmt = select(Appointment).where(Appointment.id == appointment_id)
    result = await db.execute(stmt)
    appointment = result.scalars().first()
    if not appointment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Appointment not found",
        )

    # Permissions check
    if current_user.role == UserRole.PATIENT and appointment.patient_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to view this appointment.",
        )
    if current_user.role == UserRole.DOCTOR and appointment.doctor_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to view this appointment.",
        )

    return appointment


@router.patch("/{appointment_id}", response_model=AppointmentOut)
async def update_appointment(
    appointment_id: uuid.UUID,
    appointment_in: AppointmentUpdate,
    db: AsyncSession = Depends(deps.get_db),
    current_user: User = Depends(deps.get_current_active_user),
) -> Any:
    stmt = select(Appointment).where(Appointment.id == appointment_id)
    result = await db.execute(stmt)
    appointment = result.scalars().first()
    if not appointment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Appointment not found",
        )

    # Permissions check
    if current_user.role == UserRole.PATIENT and appointment.patient_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to update this appointment.",
        )
    if current_user.role == UserRole.DOCTOR and appointment.doctor_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to update this appointment.",
        )

    # Update logic
    if appointment_in.status is not None:
        # A Patient can cancel, but only Admin/Doctor can complete or mark rescheduled
        if current_user.role == UserRole.PATIENT and appointment_in.status != AppointmentStatus.CANCELLED:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Patients can only cancel appointments.",
            )
        appointment.status = appointment_in.status

    # Handle timing updates (rescheduling)
    if appointment_in.start_time is not None or appointment_in.end_time is not None:
        start_time = appointment_in.start_time or appointment.start_time
        end_time = appointment_in.end_time or appointment.end_time

        # Check conflict
        has_conflict, error_msg = await has_appointment_conflict(
            db=db,
            doctor_id=appointment.doctor_id,
            patient_id=appointment.patient_id,
            start_time=start_time,
            end_time=end_time,
            exclude_appointment_id=appointment.id,
        )
        if has_conflict:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=error_msg,
            )

        appointment.start_time = start_time
        appointment.end_time = end_time

    await db.commit()
    await db.refresh(appointment)
    return appointment


@router.delete("/{appointment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_appointment(
    appointment_id: uuid.UUID,
    db: AsyncSession = Depends(deps.get_db),
    current_user: User = Depends(deps.get_current_active_user),
) -> None:
    stmt = select(Appointment).where(Appointment.id == appointment_id)
    result = await db.execute(stmt)
    appointment = result.scalars().first()
    if not appointment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Appointment not found",
        )

    # Only Admin can hard delete an appointment. 
    # Patients and Doctors should update status to CANCELLED instead.
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admin accounts can delete appointments. Use the cancel status instead.",
        )

    await db.delete(appointment)
    await db.commit()
