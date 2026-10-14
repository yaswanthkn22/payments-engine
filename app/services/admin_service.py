import uuid
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import settings
from app.core.security import hash_password, verify_password, create_jwt_token
from app.domain.admin import Admin
from app.dto.admin_dto import (
    CheckEmailRequest,
    CheckEmailResponse,
    SetupAdminRequest,
    AdminLoginRequest
)
from app.repositories.admin_repo import AdminRepository

class AdminService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.admin_repo = AdminRepository(session)

    async def check_email(self, req: CheckEmailRequest) -> CheckEmailResponse:
        email = req.email.strip().lower()
        if email not in settings.admin_emails_set:
            return CheckEmailResponse(
                allowed=False,
                exists=False,
                email=email,
                message="Email is not authorized for administrative access."
            )

        admin = await self.admin_repo.get_by_email(email)
        if admin:
            return CheckEmailResponse(
                allowed=True,
                exists=True,
                email=email,
                message="Admin account found. Please enter your password."
            )
        else:
            return CheckEmailResponse(
                allowed=True,
                exists=False,
                email=email,
                message="Whitelisted email detected. Please set up your admin profile and password."
            )

    async def setup_admin(self, req: SetupAdminRequest) -> tuple[Admin, str]:
        email = req.email.strip().lower()
        if email not in settings.admin_emails_set:
            raise ValueError("Email is not authorized for administrative access.")

        existing = await self.admin_repo.get_by_email(email)
        if existing:
            raise ValueError("Admin account already exists. Please log in.")

        pwd_hash, salt = hash_password(req.password)
        admin = Admin(
            id=str(uuid.uuid4()),
            name=req.name.strip(),
            email=email,
            password_hash=pwd_hash,
            password_salt=salt
        )
        await self.admin_repo.create(admin)
        await self.session.commit()

        token = create_jwt_token(
            payload={"sub": admin.id, "email": admin.email, "name": admin.name},
            expires_in_seconds=settings.JWT_EXPIRE_HOURS * 3600
        )
        return admin, token

    async def login(self, req: AdminLoginRequest) -> tuple[Admin, str]:
        email = req.email.strip().lower()
        if email not in settings.admin_emails_set:
            raise ValueError("Email is not authorized for administrative access.")

        admin = await self.admin_repo.get_by_email(email)
        if not admin:
            raise ValueError("Admin account has not been set up yet. Please complete setup first.")

        if not verify_password(req.password, admin.password_hash, admin.password_salt):
            raise ValueError("Invalid email or password.")

        token = create_jwt_token(
            payload={"sub": admin.id, "email": admin.email, "name": admin.name},
            expires_in_seconds=settings.JWT_EXPIRE_HOURS * 3600
        )
        return admin, token

    async def get_admin_by_id(self, admin_id: str) -> Optional[Admin]:
        return await self.admin_repo.get_by_id(admin_id)
