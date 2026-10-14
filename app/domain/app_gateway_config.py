from typing import Dict, Any
from sqlalchemy import Integer, String, Boolean, Text, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from app.domain.base import Base
from app.core.security import decrypt_credentials, encrypt_credentials

class AppGatewayConfig(Base):
    __tablename__ = "app_gateway_configs"
    __table_args__ = (
        UniqueConstraint("app_id", "gateway", name="uq_app_gateway"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    app_id: Mapped[str] = mapped_column(ForeignKey("apps.id", ondelete="CASCADE"), nullable=False)
    gateway: Mapped[str] = mapped_column(String(32), nullable=False)  # GatewayType value
    encrypted_credentials: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    @property
    def credentials(self) -> Dict[str, Any]:
        """Automatically decrypts the ciphertext into a Python dictionary."""
        if not self.encrypted_credentials:
            return {}
        return decrypt_credentials(self.encrypted_credentials)

    @credentials.setter
    def credentials(self, data: Dict[str, Any]) -> None:
        """Encrypts a Python dictionary and stores it as ciphertext at rest."""
        self.encrypted_credentials = encrypt_credentials(data)

