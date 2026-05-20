from sqlalchemy import Column, BigInteger, Text, DateTime, ForeignKey, UniqueConstraint, func
from .Base import Base


class Subtitle(Base):
    __tablename__ = "subtitles"

    id         = Column(BigInteger, primary_key=True, autoincrement=True)
    video_id   = Column(BigInteger, ForeignKey("videos.id", ondelete="CASCADE"), nullable=False)
    lang       = Column(Text, nullable=False)
    label      = Column(Text)
    vtt_url    = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        UniqueConstraint("video_id", "lang", name="uq_subtitles_video_lang"),
    )

    def to_dict(self):
        return {
            "id":         self.id,
            "video_id":   self.video_id,
            "lang":       self.lang,
            "label":      self.label,
            "vtt_url":    self.vtt_url,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
