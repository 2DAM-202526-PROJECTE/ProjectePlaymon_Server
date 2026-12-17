from flask import jsonify, Blueprint, request
from werkzeug.security import generate_password_hash
from api.Models.Base import SessionLocal
from api.Services.UserService import UserService
import sqlalchemy.exc

user_create_bp = Blueprint("user_create", __name__)

@user_create_bp.post("/api/users")
def create_user():
    data = request.get_json(silent=True) or {}

    # El registre és públic: el rol, l'estat i el pla els posem nosaltres, no qui es registra.
    username = (data.get("username") or "").strip()
    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip()
    password = (data.get("password") or "").strip()

    if not username:
        return jsonify({"error": "Falta 'username'"}), 400
    if not name:
        return jsonify({"error": "Falta 'name'"}), 400
    if not email:
        return jsonify({"error": "Falta 'email'"}), 400
    if not password:
        return jsonify({"error": "Falta 'password'"}), 400

    db = SessionLocal()
    try:
        user_data = {
            "username": username,
            "name": name,
            "email": email,
            "role": "user",
            "is_active": True,
            "password_hash": generate_password_hash(password),
            "pla_pagament": "basic"
        }
        user = UserService.create(db, user_data)
        return jsonify(user.to_dict()), 201

    except sqlalchemy.exc.IntegrityError:
        db.rollback()
        return jsonify({"error": "username o email ja existeix"}), 409
    except Exception as e:
        db.rollback()
        return jsonify({"error": "Error BD", "detail": str(e)}), 500
    finally:
        db.close()
