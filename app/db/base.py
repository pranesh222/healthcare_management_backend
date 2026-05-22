# Import all the models, so that Base has them before being
# imported by Alembic/env.py
from app.models.user import Base  # noqa
from app.models.user import User  # noqa
from app.models.doctor import Doctor  # noqa
from app.models.patient import Patient  # noqa
from app.models.appointment import Appointment  # noqa
