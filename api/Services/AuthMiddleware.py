"""
AuthMiddleware: decorador @require_auth reusable per a blueprints protegits.

Funcions:
  1. Valida el JWT del header Authorization: Bearer <token>
  2. Comprova que active_sessions.revoked_at IS NULL per al jti del token
  3. Comprova que l'usuari existeix i està actiu, i en llegeix el rol
  4. Actualitza last_seen de la sessió
  5. Injecta request.user_id / request.user_role / request.jti

Si qualsevol comprovació falla, retorna 401 i NO crida el handler.
"""

from functools import wraps
from flask import request, jsonify
from sqlalchemy import text
from datetime import datetime, timezone
import jwt
import os

from api.Models.Base import SessionLocal

JWT_SECRET = os.getenv("JWT_SECRET", "your-secret-key-change-in-production")
JWT_ALGORITHM = "HS256"


def _extract_token():
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        return None
    return auth[7:].strip() or None


def _decode_token(token):
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM]), None
    except jwt.ExpiredSignatureError:
        return None, ({"error": "Token expirat"}, 401)
    except jwt.InvalidTokenError:
        return None, ({"error": "Token invàlid"}, 401)


def _sessio_actual(db):
    """
    Retorna (sessio, None) si el token és vàlid, o (None, (body, codi)) si no ho és.

    El rol es llegeix de la BD i no del token: un token dura 30 dies, i si a algú li
    traiem el rol d'admin o li desactivem el compte ha de tenir efecte al moment.
    """
    token = _extract_token()
    if not token:
        return None, ({"error": "Token no proporcionat"}, 401)

    payload, err = _decode_token(token)
    if err:
        return None, err

    user_id = payload.get("id")
    jti = payload.get("jti")
    if not user_id:
        return None, ({"error": "Token invàlid"}, 401)

    # Comprovar la sessió activa (només si el token porta jti — tokens
    # antics emesos abans del refactor encara seran acceptats).
    if jti:
        row = db.execute(text(
            "SELECT id, revoked_at FROM active_sessions WHERE jti = :jti"
        ), {"jti": jti}).fetchone()

        if row is None:
            return None, ({"error": "Sessió no reconeguda"}, 401)
        if row.revoked_at is not None:
            return None, ({"error": "Sessió revocada"}, 401)

    user = db.execute(text(
        "SELECT role, is_active FROM users WHERE id = :uid"
    ), {"uid": user_id}).fetchone()
    if user is None:
        return None, ({"error": "Usuari no trobat"}, 401)
    if not user.is_active:
        return None, ({"error": "Compte d'usuari desactivat"}, 401)

    # Actualitza last_seen
    if jti:
        db.execute(text(
            "UPDATE active_sessions SET last_seen = :now WHERE id = :sid"
        ), {"now": datetime.now(timezone.utc), "sid": row.id})
        db.commit()

    return {"user_id": user_id, "role": user.role or "user", "jti": jti}, None


def require_auth(require_admin=False):
    """
    Decorador. Si require_admin=True nomes deixa passar role in ('admin','support').

    Ús:
        @user_security_bp.get("/api/users/me/sessions")
        @require_auth()
        def llista_sessions():
            uid = request.user_id
            ...
    """
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            db = SessionLocal()
            try:
                sessio, err = _sessio_actual(db)
                if err:
                    body, code = err
                    return jsonify(body), code

                if require_admin and sessio["role"] not in ("admin", "support"):
                    return jsonify({"error": "Accés denegat"}), 403

                # Injectem dades al request perquè el handler les pugui llegir
                request.user_id = sessio["user_id"]
                request.user_role = sessio["role"]
                request.jti = sessio["jti"]

                return fn(*args, **kwargs)
            except Exception as e:
                db.rollback()
                return jsonify({"error": "Error autenticació", "detail": str(e)}), 500
            finally:
                db.close()

        return wrapper
    return decorator


def es_propietari_o_admin(user_id):
    """Dins d'una ruta amb @require_auth: la dada és de qui la demana, o és un admin."""
    return request.user_role == "admin" or str(request.user_id) == str(user_id)


def pot_veure_privat(db, user_id):
    """Per a rutes públiques: qui la demana (si porta token) és el propietari o un admin?"""
    sessio, _ = _sessio_actual(db)
    return bool(sessio) and (sessio["role"] == "admin" or str(sessio["user_id"]) == str(user_id))
