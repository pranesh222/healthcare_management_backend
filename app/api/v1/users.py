import uuid
import logging
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.api import deps
from app.core import security
from app.models.user import User, UserRole
from app.models.doctor import Doctor
from app.models.patient import Patient
from app.schemas.user import UserCreate, UserOut

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def register_user(
    user_in: UserCreate,
    db: AsyncSession = Depends(deps.get_db),
    current_user: User | None = Depends(deps.get_current_user_optional)
) -> Any:
    logger.info(f"Register request for email: {user_in.email}, role: {user_in.role}")
    logger.info(f"Current user: {current_user.email if current_user else None}, role: {current_user.role if current_user else None}")
    
    # Check if user already exists
    stmt = select(User).where(User.email == user_in.email)
    result = await db.execute(stmt)
    if result.scalars().first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The user with this email already exists in the system.",
        )

    # Permission check for roles
    if user_in.role in [UserRole.ADMIN, UserRole.DOCTOR]:
        # For ADMIN/DOCTOR registration, user must be authenticated and have ADMIN role
        if not current_user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required to register non-patient accounts. Please log in as an Administrator first.",
            )
        if current_user.role != UserRole.ADMIN:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only admin accounts can register doctor or admin users.",
            )

    # Create new User
    db_user = User(
        email=user_in.email,
        hashed_password=security.get_password_hash(user_in.password),
        role=user_in.role,
        is_active=user_in.is_active,
    )
    db.add(db_user)
    await db.flush()  # Flush to generate UUID

    # Build profile based on role
    if user_in.role == UserRole.DOCTOR:
        logger.info(f"Creating doctor profile. doctor_profile: {user_in.doctor_profile}")
        if not user_in.doctor_profile:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Doctor profile details are required for DOCTOR role.",
            )
        # Check if license_number is unique
        lic_stmt = select(Doctor).where(Doctor.license_number == user_in.doctor_profile.license_number)
        lic_res = await db.execute(lic_stmt)
        if lic_res.scalars().first():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A doctor profile with this license number already exists.",
            )

        db_doctor = Doctor(
            id=db_user.id,
            specialty=user_in.doctor_profile.specialty,
            license_number=user_in.doctor_profile.license_number,
        )
        db.add(db_doctor)
        logger.info(f"Doctor profile created for user {db_user.id}")

    elif user_in.role == UserRole.PATIENT:
        logger.info(f"Creating patient profile. patient_profile: {user_in.patient_profile}")
        if not user_in.patient_profile:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Patient profile details are required for PATIENT role.",
            )
        db_patient = Patient(
            id=db_user.id,
            date_of_birth=user_in.patient_profile.date_of_birth,
            phone_number=user_in.patient_profile.phone_number,
        )
        db.add(db_patient)
        logger.info(f"Patient profile created for user {db_user.id}")

    logger.info(f"Committing transaction for user {db_user.id}")
    await db.commit()
    logger.info(f"User {db_user.id} successfully registered")
    
    # Eagerly load relationship profiles to return correct response
    stmt = select(User).where(User.id == db_user.id).options(
        selectinload(User.doctor_profile),
        selectinload(User.patient_profile),
    )
    result = await db.execute(stmt)
    return result.scalars().first()


@router.get("/", response_model=list[UserOut])
async def list_users(
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(deps.get_db),
    current_user: User = Depends(deps.RoleChecker([UserRole.ADMIN])),
) -> Any:
    stmt = (
        select(User)
        .options(selectinload(User.doctor_profile), selectinload(User.patient_profile))
        .offset(skip)
        .limit(limit)
    )
    result = await db.execute(stmt)
    return result.scalars().all()


@router.get("/{user_id}", response_model=UserOut)
async def get_user_by_id(
    user_id: uuid.UUID,
    db: AsyncSession = Depends(deps.get_db),
    current_user: User = Depends(deps.get_current_active_user),
) -> Any:
    if current_user.role != UserRole.ADMIN and current_user.id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to view this user profile.",
        )

    stmt = (
        select(User)
        .where(User.id == user_id)
        .options(selectinload(User.doctor_profile), selectinload(User.patient_profile))
    )
    result = await db.execute(stmt)
    user = result.scalars().first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    return user
