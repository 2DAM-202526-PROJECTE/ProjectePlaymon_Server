from sqlalchemy.orm import Session
from api.Models.Subtitle import Subtitle
from typing import List, Optional


LANG_LABELS = {
    "ca": "Català",
    "es": "Español",
    "en": "English",
    "fr": "Français",
    "pt": "Português",
    "de": "Deutsch",
    "it": "Italiano",
}


class SubtitleService:
    @staticmethod
    def list_by_video(db: Session, video_id: int) -> List[Subtitle]:
        return (
            db.query(Subtitle)
            .filter(Subtitle.video_id == video_id)
            .order_by(Subtitle.lang.asc())
            .all()
        )

    @staticmethod
    def get_by_video_lang(db: Session, video_id: int, lang: str) -> Optional[Subtitle]:
        return (
            db.query(Subtitle)
            .filter(Subtitle.video_id == video_id, Subtitle.lang == lang)
            .first()
        )

    @staticmethod
    def upsert(db: Session, video_id: int, lang: str, vtt_url: str, label: Optional[str] = None) -> Subtitle:
        existing = SubtitleService.get_by_video_lang(db, video_id, lang)
        if existing:
            existing.vtt_url = vtt_url
            if label:
                existing.label = label
            db.commit()
            db.refresh(existing)
            return existing
        sub = Subtitle(
            video_id=video_id,
            lang=lang,
            vtt_url=vtt_url,
            label=label or LANG_LABELS.get(lang, lang.upper()),
        )
        db.add(sub)
        db.commit()
        db.refresh(sub)
        return sub

    @staticmethod
    def delete(db: Session, subtitle_id: int) -> bool:
        sub = db.query(Subtitle).filter(Subtitle.id == subtitle_id).first()
        if not sub:
            return False
        db.delete(sub)
        db.commit()
        return True
