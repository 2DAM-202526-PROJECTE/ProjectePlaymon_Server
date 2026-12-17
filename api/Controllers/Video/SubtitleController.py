from flask import jsonify, Blueprint, request
import io
import re
import os
import cloudinary
import cloudinary.uploader
from api.Models.Base import SessionLocal
from api.Services.SubtitleService import SubtitleService, LANG_LABELS
from api.Services.VideoService import VideoService
from api.Services.AuthMiddleware import require_auth, es_propietari_o_admin
from api.Models.Subtitle import Subtitle


def _cloudinary_configured():
    url = os.getenv("CLOUDINARY_URL", "")
    if url:
        cloudinary.config(cloudinary_url=url)
    return url


subtitle_bp = Blueprint("subtitles", __name__)

ALLOWED_SUB_EXTS = {"vtt", "srt"}
MAX_SUB_SIZE = 2 * 1024 * 1024  # 2 MB


def _ext(filename):
    return filename.rsplit(".", 1)[1].lower() if "." in filename else ""


def _srt_to_vtt(srt_text: str) -> str:
    """Converteix SRT a WebVTT (canvia coma → punt en els timestamps)."""
    body = re.sub(r"(\d{2}:\d{2}:\d{2}),(\d{3})", r"\1.\2", srt_text.replace("\r", ""))
    return "WEBVTT\n\n" + body.lstrip()


def upload_subtitle_to_cloudinary(content_bytes: bytes, video_id: int, lang: str):
    """Puja el VTT a Cloudinary com a resource raw. Retorna (url, error)."""
    if not _cloudinary_configured():
        return None, "CLOUDINARY_URL no configurat"
    try:
        result = cloudinary.uploader.upload(
            io.BytesIO(content_bytes),
            resource_type="raw",
            folder=f"playmon/subtitles/{video_id}",
            public_id=f"{lang}",
            overwrite=True,
            format="vtt",
        )
        url = result.get("secure_url")
        return (url or None), (None if url else "URL buida")
    except Exception as e:
        return None, str(e)


def process_subtitle_upload(db, video_id: int, file_storage, lang: str):
    """
    Llegeix el FileStorage, converteix SRT→VTT si cal, puja a Cloudinary
    i fa upsert a la BD. Retorna (subtitle_dict_or_None, error_or_None).
    """
    if not file_storage or not file_storage.filename:
        return None, "Fitxer no vàlid"

    ext = _ext(file_storage.filename)
    if ext not in ALLOWED_SUB_EXTS:
        return None, f"Extensió no permesa (només {', '.join(ALLOWED_SUB_EXTS)})"

    raw = file_storage.read()
    if not raw:
        return None, "Fitxer buit"
    if len(raw) > MAX_SUB_SIZE:
        return None, "Fitxer de subtítols massa gran (màxim 2 MB)"

    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        try:
            text = raw.decode("latin-1")
        except Exception:
            return None, "No s'ha pogut decodificar el fitxer"

    if ext == "srt":
        text = _srt_to_vtt(text)
    elif not text.lstrip().upper().startswith("WEBVTT"):
        text = "WEBVTT\n\n" + text.lstrip()

    url, err = upload_subtitle_to_cloudinary(text.encode("utf-8"), video_id, lang)
    if not url:
        return None, f"Error pujant subtítols: {err}"

    sub = SubtitleService.upsert(
        db,
        video_id=video_id,
        lang=lang,
        vtt_url=url,
        label=LANG_LABELS.get(lang),
    )
    return sub.to_dict(), None


@subtitle_bp.get("/api/videos/<int:video_id>/subtitles")
def list_subtitles(video_id):
    db = SessionLocal()
    try:
        rows = SubtitleService.list_by_video(db, video_id)
        return jsonify({"subtitles": [r.to_dict() for r in rows]}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        db.close()


@subtitle_bp.post("/api/videos/<int:video_id>/subtitles")
@require_auth()
def upload_subtitle(video_id):
    db = SessionLocal()
    try:
        video = VideoService.get_by_id(db, video_id)
        if not video:
            return jsonify({"error": "Vídeo no trobat"}), 404
        if not es_propietari_o_admin(video.user_id):
            return jsonify({"error": "Accés denegat"}), 403

        f = request.files.get("file") or request.files.get("subtitle")
        lang = (request.form.get("lang") or "ca").strip().lower()
        if not f:
            return jsonify({"error": "Falta el camp 'file'"}), 400

        sub, err = process_subtitle_upload(db, video_id, f, lang)
        if err:
            return jsonify({"error": err}), 400
        return jsonify(sub), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        db.close()


@subtitle_bp.delete("/api/subtitles/<int:subtitle_id>")
@require_auth()
def delete_subtitle(subtitle_id):
    db = SessionLocal()
    try:
        sub = db.query(Subtitle).filter(Subtitle.id == subtitle_id).first()
        if not sub:
            return jsonify({"error": "Subtítol no trobat"}), 404
        video = VideoService.get_by_id(db, sub.video_id)
        if not es_propietari_o_admin(video.user_id if video else None):
            return jsonify({"error": "Accés denegat"}), 403

        SubtitleService.delete(db, subtitle_id)
        return jsonify({"message": "Subtítol eliminat"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        db.close()
