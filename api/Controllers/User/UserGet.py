from flask import jsonify, Blueprint, request
from api.Models.Base import SessionLocal
from api.Services.UserService import UserService
from api.Services.AuthMiddleware import require_auth, es_propietari_o_admin

user_get_bp = Blueprint("user_get", __name__)

@user_get_bp.get("/api/users")
@require_auth(require_admin=True)
def get_users():
    db = SessionLocal()
    try:
        users = UserService.get_all(db)
        return jsonify([u.to_dict() for u in users])
    finally:
        db.close()

@user_get_bp.get("/api/users/<int:user_id>")
@require_auth()
def get_user(user_id):
    if not es_propietari_o_admin(user_id):
        return jsonify({"error": "Accés denegat"}), 403

    db = SessionLocal()
    try:
        user = UserService.get_by_id(db, user_id)
        if not user:
            return jsonify({"error": "Usuari no trobat"}), 404
        return jsonify(user.to_dict())
    finally:
        db.close()

@user_get_bp.get("/api/users/me")
@require_auth()
def get_current_user():
    db = SessionLocal()
    try:
        user = UserService.get_by_id(db, request.user_id)
        return jsonify(user.to_dict()), 200
    finally:
        db.close()
