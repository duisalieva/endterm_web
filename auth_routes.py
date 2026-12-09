"""JWT authentication and owner-only user/profile CRUD endpoints."""
import re
from flask import Blueprint, jsonify, request
from flask_jwt_extended import (
    JWTManager, create_access_token, get_jwt, get_jwt_identity, jwt_required
)
from psycopg2.errors import UniqueViolation
from psycopg2.extras import RealDictCursor
from werkzeug.security import check_password_hash, generate_password_hash
from db import get_connection

auth_bp = Blueprint("auth", __name__)


def json_object():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else None


def check_username(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_]{3,50}", value.strip()):
        return None
    return value.strip().lower()


def check_new_password(value):
    return isinstance(value, str) and 8 <= len(value) <= 128


def own_user_id():
    return int(get_jwt_identity())


def user_response(cur, user_id):
    cur.execute("""
        SELECT u.id, u.username, u.created_at,
               p.display_name, p.favorite_fragrance_family
        FROM users u LEFT JOIN user_profiles p ON p.user_id = u.id
        WHERE u.id = %s
    """, (user_id,))
    return cur.fetchone()


def setup_auth(app):
    manager = JWTManager(app)

    @manager.token_in_blocklist_loader
    def is_token_revoked(_jwt_header, payload):
        try:
            user_id = int(payload["sub"])
            claim_version = payload.get("ver")
        except (KeyError, ValueError, TypeError):
            return True
        connection = get_connection()
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT token_version FROM users WHERE id = %s", (user_id,))
                row = cursor.fetchone()
                if row is None or row[0] != claim_version:
                    return True
                cursor.execute("SELECT 1 FROM revoked_tokens WHERE jti = %s", (payload.get('jti'),))
                return cursor.fetchone() is not None
        finally:
            connection.close()

    @manager.unauthorized_loader
    def missing_token(reason):
        return jsonify({"error": reason}), 401

    @manager.invalid_token_loader
    def bad_token(reason):
        return jsonify({"error": reason}), 401

    @manager.expired_token_loader
    def expired_token(_header, _payload):
        return jsonify({"error": "Token expired. Please log in again."}), 401

    @manager.revoked_token_loader
    def revoked_token(_header, _payload):
        return jsonify({"error": "Token revoked. Please log in again."}), 401

    app.register_blueprint(auth_bp)


@auth_bp.route("/api/auth/signup", methods=["POST"])
def signup():
    data = json_object()
    if data is None:
        return jsonify({"error": "JSON object required"}), 400
    username = check_username(data.get("username"))
    if username is None:
        return jsonify({"error": "Username must be 3-50 letters, numbers or underscores"}), 400
    if not check_new_password(data.get("password")):
        return jsonify({"error": "Password must be 8-128 characters"}), 400
    connection = get_connection()
    try:
        with connection:
            with connection.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("""
                    INSERT INTO users (username, password_hash)
                    VALUES (%s, %s) RETURNING id
                """, (username, generate_password_hash(data["password"])))
                user_id = cur.fetchone()["id"]
                cur.execute("""
                    INSERT INTO user_profiles (user_id, display_name)
                    VALUES (%s, %s)
                """, (user_id, username))
                user = user_response(cur, user_id)
        return jsonify({"message": "Account created", "user": user}), 201
    except UniqueViolation:
        return jsonify({"error": "Username already exists"}), 409
    finally:
        connection.close()


@auth_bp.route("/api/auth/login", methods=["POST"])
def login():
    data = json_object()
    if data is None:
        return jsonify({"error": "JSON object required"}), 400
    if not isinstance(data.get("username"), str) or not isinstance(data.get("password"), str):
        return jsonify({"error": "Username and password are required"}), 400
    connection = get_connection()
    try:
        with connection.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                SELECT id, username, password_hash, token_version
                FROM users WHERE LOWER(username) = LOWER(%s)
            """, (data["username"].strip(),))
            user = cur.fetchone()
            if not user or not check_password_hash(user["password_hash"], data["password"]):
                return jsonify({"error": "Invalid username or password"}), 401
            details = user_response(cur, user["id"])
        token = create_access_token(
            identity=str(user["id"]),
            additional_claims={"ver": user["token_version"]},
        )
        return jsonify({"access_token": token, "user": details}), 200
    finally:
        connection.close()


@auth_bp.route("/api/auth/me", methods=["GET"])
@jwt_required()
def get_me():
    connection = get_connection()
    try:
        with connection.cursor(cursor_factory=RealDictCursor) as cur:
            return jsonify(user_response(cur, own_user_id())), 200
    finally:
        connection.close()


@auth_bp.route("/api/auth/me", methods=["PUT"])
@jwt_required()
def update_me():
    data = json_object()
    if data is None:
        return jsonify({"error": "JSON object required"}), 400
    username = check_username(data.get("username"))
    if username is None:
        return jsonify({"error": "Username must be 3-50 letters, numbers or underscores"}), 400
    connection = get_connection()
    try:
        with connection:
            with connection.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("UPDATE users SET username = %s WHERE id = %s", (username, own_user_id()))
                user = user_response(cur, own_user_id())
        return jsonify(user), 200
    except UniqueViolation:
        return jsonify({"error": "Username already exists"}), 409
    finally:
        connection.close()


@auth_bp.route("/api/auth/username", methods=["PATCH"])
@jwt_required()
def update_username():
    return update_me()


@auth_bp.route("/api/auth/password", methods=["PATCH"])
@jwt_required()
def update_password():
    data = json_object()
    if data is None:
        return jsonify({"error": "JSON object required"}), 400
    if not isinstance(data.get("current_password"), str):
        return jsonify({"error": "Current password is required"}), 400
    if not check_new_password(data.get("new_password")):
        return jsonify({"error": "New password must be 8-128 characters"}), 400
    connection = get_connection()
    try:
        with connection:
            with connection.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("SELECT password_hash FROM users WHERE id = %s FOR UPDATE", (own_user_id(),))
                user = cur.fetchone()
                if not user or not check_password_hash(user["password_hash"], data["current_password"]):
                    return jsonify({"error": "Current password is incorrect"}), 400
                if data["current_password"] == data["new_password"]:
                    return jsonify({"error": "New password must be different"}), 400
                cur.execute("""
                    UPDATE users SET password_hash = %s, token_version = token_version + 1
                    WHERE id = %s
                """, (generate_password_hash(data["new_password"]), own_user_id()))
        return jsonify({"message": "Password updated. Please log in again."}), 200
    finally:
        connection.close()


@auth_bp.route("/api/auth/me", methods=["DELETE"])
@jwt_required()
def delete_account():
    connection = get_connection()
    try:
        with connection:
            with connection.cursor() as cur:
                cur.execute("DELETE FROM users WHERE id = %s RETURNING id", (own_user_id(),))
                deleted = cur.fetchone()
        return jsonify({"message": "Account deleted"}), 200 if deleted else 404
    finally:
        connection.close()


@auth_bp.route("/api/profile", methods=["GET"])
@jwt_required()
def get_profile():
    connection = get_connection()
    try:
        with connection.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT * FROM user_profiles WHERE user_id = %s", (own_user_id(),))
            profile = cur.fetchone()
        if profile is None:
            return jsonify({"error": "Profile not found"}), 404
        return jsonify(profile), 200
    finally:
        connection.close()


def profile_values(data):
    if data is None:
        return None, "JSON object required"
    values = {}
    for name in ("display_name", "favorite_fragrance_family"):
        if name in data:
            val = data[name]
            length = 100
            if not isinstance(val, str) or len(val.strip()) > length:
                return None, f"{name} must be text up to {length} characters"
            values[name] = val.strip()
    return values, None


@auth_bp.route("/api/profile", methods=["POST"])
@jwt_required()
def create_profile():
    data, error = profile_values(json_object())
    if error:
        return jsonify({"error": error}), 400
    if not data:
        return jsonify({"error": "Provide profile fields"}), 400
    connection = get_connection()
    try:
        with connection:
            with connection.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("SELECT user_id FROM user_profiles WHERE user_id = %s", (own_user_id(),))
                if cur.fetchone():
                    return jsonify({"error": "Profile already exists"}), 409
                cur.execute("""
                    INSERT INTO user_profiles (user_id, display_name, favorite_fragrance_family)
                    VALUES (%s, %s, %s) RETURNING *
                """, (own_user_id(), data.get("display_name", ""),
                      data.get("favorite_fragrance_family", "")))
                profile = cur.fetchone()
        return jsonify(profile), 201
    finally:
        connection.close()


@auth_bp.route("/api/profile", methods=["PUT", "PATCH"])
@jwt_required()
def edit_profile():
    data, error = profile_values(json_object())
    if error:
        return jsonify({"error": error}), 400
    if request.method == "PUT" and ("display_name" not in data or "favorite_fragrance_family" not in data):
        return jsonify({"error": "PUT requires both profile fields"}), 400
    if not data:
        return jsonify({"error": "Provide profile fields"}), 400
    connection = get_connection()
    try:
        with connection:
            with connection.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("""
                    UPDATE user_profiles SET
                      display_name = COALESCE(%s, display_name),
                      favorite_fragrance_family = COALESCE(%s, favorite_fragrance_family)
                    WHERE user_id = %s RETURNING *
                """, (data.get("display_name"), data.get("favorite_fragrance_family"), own_user_id()))
                profile = cur.fetchone()
        if profile is None:
            return jsonify({"error": "Profile not found"}), 404
        return jsonify(profile), 200
    finally:
        connection.close()


@auth_bp.route("/api/profile", methods=["DELETE"])
@jwt_required()
def delete_profile():
    connection = get_connection()
    try:
        with connection:
            with connection.cursor() as cur:
                cur.execute("DELETE FROM user_profiles WHERE user_id = %s RETURNING user_id", (own_user_id(),))
                deleted = cur.fetchone()
        return jsonify({"message": "Profile deleted"}), 200 if deleted else 404
    finally:
        connection.close()


@auth_bp.route("/api/auth/logout", methods=["POST"])
@jwt_required()
def logout():
    """Revoke only this access token; other devices remain logged in."""
    token = get_jwt()
    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    """INSERT INTO revoked_tokens (jti, user_id, expires_at)
                       VALUES (%s, %s, to_timestamp(%s))
                       ON CONFLICT (jti) DO NOTHING""",
                    (token['jti'], own_user_id(), token['exp'])
                )
        return jsonify({"message": "Logged out on this device"}), 200
    finally:
        conn.close()
