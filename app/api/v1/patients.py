import uuid
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.api import deps
from app.models.patient import Patient
from app.models.user import User, UserRole
from app.schemas.patient import PatientOut

router = APIRouter()


@router.get("/", response_model=list[PatientOut])
async def list_patients(
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(deps.get_db),
    # Only Admin or Doctor can list all patients
    current_user: User = Depends(deps.RoleChecker([UserRole.ADMIN, UserRole.DOCTOR])),
) -> Any:
    stmt = select(Patient).offset(skip).limit(limit)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.get("/{patient_id}", response_model=PatientOut)
async def get_patient_by_id(
    patient_id: uuid.UUID,
    db: AsyncSession = Depends(deps.get_db),
    current_user: User = Depends(deps.get_current_active_user),
) -> Any:
    # Patients can only see their own profile, Doctors/Admins can see any profile
    if current_user.role == UserRole.PATIENT and current_user.id != patient_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to view this patient profile.",
        )

    stmt = select(Patient).where(Patient.id == patient_id)
    result = await db.execute(stmt)
    patient = result.scalars().first()
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient profile not found",
        )
    return patient
