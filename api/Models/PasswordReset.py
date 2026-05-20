from sqlalchemy import Column, BigInteger, Text, DateTime, ForeignKey, func
from .Base import Base


class PasswordReset(Base):
    __tablename__ = "password_resets"

    id         = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id    = Column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    token      = Column(Text, nullable=False, unique=True)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    used_at    = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    def to_dict(self):
        return {
            "id":         self.id,
            "user_id":    self.user_id,
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
            "used_at":    self.used_at.isoformat() if self.used_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
