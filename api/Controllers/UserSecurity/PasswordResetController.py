"""
Blueprint password_reset_bp: flux de recuperació de contrasenya per email.

POST /api/password-reset/request   → genera token i envia email
POST /api/password-reset/confirm   → valida token i canvia contrasenya
"""
import os
import secrets
from datetime import datetime, timezone, timedelta
from flask import Blueprint, jsonify, request
from sqlalchemy import text
from werkzeug.security import generate_password_hash

from api.Models.Base import SessionLocal
from api.Services.EmailService import send_password_reset


password_reset_bp = Blueprint("password_reset", __name__)

TOKEN_TTL_MINUTES = 30


def _frontend_base_url():
    return os.getenv("FRONTEND_URL", "http://localhost:5173").rstrip("/")


# ── POST /api/password-reset/request ──────────────────────────────────────────
@password_reset_bp.post("/api/password-reset/request")
def request_password_reset():
    """Genera un token de reset i envia email amb l'enllaç.

    Retorna 200 sempre per evitar enumeration: l'atacant no pot saber
    si un email està registrat o no.
    """
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()

    if not email:
        return jsonify({"error": "Falta 'email'"}), 400

    db = SessionLocal()
    try:
        user = db.execute(text(
            "SELECT id, username, email, recovery_email FROM users WHERE LOWER(email) = :email OR LOWER(recovery_email) = :email"
        ), {"email": email}).fetchone()

        if not user:
            # Anti-enumeration: respon OK encara que l'email no existeixi.
            return jsonify({"ok": True}), 200

        # Invalida tokens previs no utilitzats d'aquest usuari
        db.execute(text("""
            UPDATE password_resets
            SET used_at = NOW()
            WHERE user_id = :uid AND used_at IS NULL
        """), {"uid": user.id})

        token = secrets.token_urlsafe(48)
        expires_at = datetime.now(timezone.utc) + timedelta(minutes=TOKEN_TTL_MINUTES)

        db.execute(text("""
            INSERT INTO password_resets (user_id, token, expires_at)
            VALUES (:uid, :tok, :exp)
        """), {"uid": user.id, "tok": token, "exp": expires_at})
        db.commit()

        reset_link = f"{_frontend_base_url()}/restablir-contrasenya?token={token}"
        target_email = user.recovery_email or user.email

        try:
            send_password_reset(target_email, reset_link, username=user.username or "")
        except Exception as e:
            print(f"[password_reset] email send failed for user {user.id}: {e}", flush=True)
            # No retornem error a l'usuari per no filtrar info; només loguem.

        return jsonify({"ok": True}), 200
    except Exception as e:
        db.rollback()
        return jsonify({"error": str(e)}), 500
    finally:
        db.close()


# ── POST /api/password-reset/confirm ──────────────────────────────────────────
@password_reset_bp.post("/api/password-reset/confirm")
def confirm_password_reset():
    """Valida el token i canvia la contrasenya. Revoca totes les sessions actives."""
    data = request.get_json(silent=True) or {}
    token = (data.get("token") or "").strip()
    new_password = (data.get("new_password") or "").strip()

    if not token or not new_password:
        return jsonify({"error": "Falten 'token' o 'new_password'"}), 400
    if len(new_password) < 8:
        return jsonify({"error": "La nova contrasenya ha de tenir mínim 8 caràcters"}), 400

    db = SessionLocal()
    try:
        row = db.execute(text("""
            SELECT id, user_id, expires_at, used_at
            FROM password_resets
            WHERE token = :tok
        """), {"tok": token}).fetchone()

        if not row:
            return jsonify({"error": "Token no vàlid"}), 400
        if row.used_at:
            return jsonify({"error": "Aquest enllaç ja s'ha utilitzat"}), 400
        if row.expires_at < datetime.now(timezone.utc):
            return jsonify({"error": "L'enllaç ha caducat. Demana'n un de nou."}), 400

        new_hash = generate_password_hash(new_password)
        now = datetime.now(timezone.utc)

        # Actualitza contrasenya
        db.execute(text("""
            UPDATE users
            SET password_hash = :ph, password_changed_at = :now
            WHERE id = :uid
        """), {"ph": new_hash, "now": now, "uid": row.user_id})

        # Marca token com utilitzat
        db.execute(text("""
            UPDATE password_resets
            SET used_at = :now
            WHERE id = :rid
        """), {"now": now, "rid": row.id})

        # Revoca totes les sessions actives de l'usuari
        db.execute(text("""
            UPDATE active_sessions
            SET revoked_at = :now
            WHERE user_id = :uid AND revoked_at IS NULL
        """), {"now": now, "uid": row.user_id})

        # Notificació
        db.execute(text("""
            INSERT INTO notifications (user_id, title, message, type, auto_type)
            VALUES (:uid, :title, :msg, 'info', 'password_reset')
        """), {
            "uid": row.user_id,
            "title": "Contrasenya restablerta",
            "msg": "La teva contrasenya s'ha restablert via email. Totes les sessions s'han tancat per seguretat."
        })

        db.commit()
        return jsonify({"ok": True}), 200
    except Exception as e:
        db.rollback()
        return jsonify({"error": str(e)}), 500
    finally:
        db.close()
