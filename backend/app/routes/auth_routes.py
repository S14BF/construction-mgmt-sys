import hashlib
import logging
import re
import secrets
import smtplib
from datetime import datetime, timedelta
from uuid import uuid4

from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import (
    create_access_token,
    create_refresh_token,
    decode_token,
    get_jwt,
    get_jwt_identity,
    get_jwt_request_location,
    jwt_required,
    set_access_cookies,
    set_refresh_cookies,
    unset_jwt_cookies,
)
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from werkzeug.security import check_password_hash, generate_password_hash

from ..defaults import DEFAULT_TASK_TEMPLATES
from ..extensions import limiter
from ..mailer import send_password_reset_email
from ..models import AuthSession, Company, Invite, TaskTemplate, User, db
from ..security import current_user, roles_required

log = logging.getLogger(__name__)
auth_bp = Blueprint("auth", __name__)
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
ALLOWED_ROLES = {"Owner", "Architect", "Sales"}
INVITE_LIFETIME = timedelta(days=7)
RESET_LIFETIME = timedelta(minutes=30)


def _email(value):
    if not isinstance(value, str):
        raise ValueError("A valid email address is required")
    normalized = value.strip().lower()
    if len(normalized) > 254 or not EMAIL_PATTERN.fullmatch(normalized):
        raise ValueError("A valid email address is required")
    return normalized


def _password(value):
    if not isinstance(value, str) or not 12 <= len(value) <= 128:
        raise ValueError("Password must be between 12 and 128 characters")
    return value


def _required_text(value, field):
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > 255:
        raise ValueError(f"{field} is required")
    return value.strip()


def _user_json(user):
    return {
        "id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "role": user.role,
        "company": {
            "id": user.company.id,
            "name": user.company.name,
        },
    }


def _hash_token(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _issue_tokens(user, session=None, bearer_transport=None):
    session_id = session.id if session else uuid4().hex
    claims = {
        "sid": session_id,
        "company_id": user.company_id,
        "role": user.role,
        "token_version": user.token_version,
    }
    access_token = create_access_token(
        identity=str(user.id), additional_claims=claims
    )
    refresh_token = create_refresh_token(
        identity=str(user.id), additional_claims=claims
    )
    refresh_jti = decode_token(refresh_token)["jti"]

    if session is None:
        session = AuthSession(
            id=session_id,
            user_id=user.id,
            refresh_jti=refresh_jti,
            expires_at=datetime.utcnow() + timedelta(days=30),
        )
        db.session.add(session)
    else:
        session.refresh_jti = refresh_jti
        session.expires_at = datetime.utcnow() + timedelta(days=30)
    db.session.commit()

    payload = {"user": _user_json(user)}
    if bearer_transport is None:
        bearer_transport = (
            request.headers.get("X-Token-Transport", "").lower() == "bearer"
        )
    if bearer_transport:
        payload.update(
            access_token=access_token,
            refresh_token=refresh_token,
            token_type="Bearer",
        )
    response = jsonify(payload)
    if not bearer_transport:
        set_access_cookies(response, access_token)
        set_refresh_cookies(response, refresh_token)
    return response


@auth_bp.route("/auth/register", methods=["POST"])
def register_company():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Request body must be a JSON object"}), 400
    try:
        company_name = _required_text(data.get("company_name"), "Company name")
        full_name = _required_text(data.get("full_name"), "Full name")
        email = _email(data.get("email"))
        password = _password(data.get("password"))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    company = Company(name=company_name)
    owner = User(
        company=company,
        full_name=full_name,
        email=email,
        password_hash=generate_password_hash(password),
        role="Owner",
    )
    db.session.add_all(
        [
            owner,
            *[
                TaskTemplate(task_name=task_name, phase=phase, company=company)
                for task_name, phase in DEFAULT_TASK_TEMPLATES
            ],
        ]
    )
    try:
        db.session.commit()
        response = _issue_tokens(owner)
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "An account with this email already exists"}), 409
    except SQLAlchemyError:
        db.session.rollback()
        log.exception("Error registering company")
        return jsonify({"error": "Could not register company"}), 500
    response.status_code = 201
    return response


@auth_bp.route("/auth/login", methods=["POST"])
@limiter.limit("5 per minute")
def login():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Email and password are required"}), 400
    try:
        email = _email(data.get("email"))
    except ValueError:
        return jsonify({"error": "Invalid email or password"}), 401
    password = data.get("password")
    user = User.query.filter_by(email=email, is_active=True).first()
    if (
        user is None
        or not isinstance(password, str)
        or not check_password_hash(user.password_hash, password)
    ):
        return jsonify({"error": "Invalid email or password"}), 401
    try:
        return _issue_tokens(user)
    except SQLAlchemyError:
        db.session.rollback()
        log.exception("Error creating login session")
        return jsonify({"error": "Could not sign in"}), 500


@auth_bp.route("/auth/refresh", methods=["POST"])
@jwt_required(refresh=True)
def refresh():
    claims = get_jwt()
    session = db.session.get(AuthSession, claims.get("sid"))
    user = db.session.get(User, int(get_jwt_identity()))
    if session is None or user is None or session.user_id != user.id:
        return jsonify({"error": "Authentication session has expired"}), 401
    try:
        response = _issue_tokens(
            user,
            session,
            bearer_transport=get_jwt_request_location() == "headers",
        )
    except SQLAlchemyError:
        db.session.rollback()
        log.exception("Error refreshing authentication session")
        return jsonify({"error": "Could not refresh session"}), 500

    return response


@auth_bp.route("/auth/logout", methods=["POST"])
@jwt_required(verify_type=False)
def logout():
    claims = get_jwt()
    session = db.session.get(AuthSession, claims.get("sid"))
    if session:
        db.session.delete(session)
        try:
            db.session.commit()
        except SQLAlchemyError:
            db.session.rollback()
            log.exception("Error ending authentication session")
            return jsonify({"error": "Could not sign out"}), 500

    response = jsonify({"message": "Signed out"})
    unset_jwt_cookies(response)
    return response


@auth_bp.route("/auth/me", methods=["GET"])
@roles_required()
def get_session_user():
    return jsonify({"user": _user_json(current_user())})


@auth_bp.route("/auth/change-password", methods=["POST"])
@roles_required()
def change_password():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Request body must be a JSON object"}), 400
    user = current_user()
    current_password = data.get("current_password", "")
    if (
        not isinstance(current_password, str)
        or not check_password_hash(user.password_hash, current_password)
    ):
        return jsonify({"error": "Current password is incorrect"}), 400
    try:
        password = _password(data.get("new_password"))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    if check_password_hash(user.password_hash, password):
        return jsonify({"error": "New password must be different"}), 400

    user.password_hash = generate_password_hash(password)
    user.token_version += 1
    AuthSession.query.filter_by(user_id=user.id).delete(
        synchronize_session=False
    )
    try:
        db.session.commit()
        return _issue_tokens(user)
    except SQLAlchemyError:
        db.session.rollback()
        log.exception("Error changing password for user %s", user.id)
        return jsonify({"error": "Could not change password"}), 500


@auth_bp.route("/auth/invites", methods=["POST"])
@roles_required("Owner")
def create_invite():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Request body must be a JSON object"}), 400
    try:
        email = _email(data.get("email"))
        role = data.get("role")
        if role not in ("Architect", "Sales"):
            raise ValueError("Role must be Architect or Sales")
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    if User.query.filter_by(email=email).first():
        return jsonify({"error": "An account with this email already exists"}), 409

    token = secrets.token_urlsafe(32)
    expires_at = datetime.utcnow() + INVITE_LIFETIME
    invite = Invite(
        company_id=current_user().company_id,
        email=email,
        role=role,
        token_hash=_hash_token(token),
        expires_at=expires_at,
        invited_by_id=current_user().id,
    )
    db.session.add(invite)
    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        log.exception("Error creating invite for company %s", current_user().company_id)
        return jsonify({"error": "Could not create invitation"}), 500

    invite_url = (
        f"{current_app.config['FRONTEND_URL']}/accept-invite"
        f"?token={token}"
    )
    return jsonify(
        {
            "invite_url": invite_url,
            "role": invite.role,
            "email": invite.email,
            "expires_at": invite.expires_at.isoformat() + "Z",
        }
    ), 201


@auth_bp.route("/auth/invites/accept", methods=["POST"])
def accept_invite():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Request body must be a JSON object"}), 400
    token = data.get("token")
    if not isinstance(token, str) or not token:
        return jsonify({"error": "Invitation token is required"}), 400
    try:
        full_name = _required_text(data.get("full_name"), "Full name")
        password = _password(data.get("password"))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    invite = (
        Invite.query.filter_by(token_hash=_hash_token(token))
        .with_for_update()
        .first()
    )
    now = datetime.utcnow()
    if invite is None or invite.used_at is not None or invite.expires_at <= now:
        return jsonify({"error": "Invitation is invalid or expired"}), 400
    if User.query.filter_by(email=invite.email).first():
        return jsonify({"error": "An account with this email already exists"}), 409

    user = User(
        company_id=invite.company_id,
        full_name=full_name,
        email=invite.email,
        password_hash=generate_password_hash(password),
        role=invite.role,
    )
    invite.used_at = now
    db.session.add(user)
    try:
        db.session.commit()
        return _issue_tokens(user)
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "Invitation has already been used"}), 409
    except SQLAlchemyError:
        db.session.rollback()
        log.exception("Error accepting invite %s", invite.id)
        return jsonify({"error": "Could not accept invitation"}), 500


@auth_bp.route("/auth/team", methods=["GET"])
@roles_required("Owner")
def get_team():
    users = (
        User.query.filter_by(company_id=current_user().company_id)
        .order_by(User.created_at)
        .all()
    )
    return jsonify(
        [
            {
                "id": user.id,
                "full_name": user.full_name,
                "email": user.email,
                "role": user.role,
                "is_active": user.is_active,
            }
            for user in users
        ]
    )


@auth_bp.route("/auth/users/<int:user_id>/password-reset", methods=["POST"])
@roles_required("Owner")
def create_password_reset(user_id):
    owner = current_user()
    user = User.query.filter_by(
        id=user_id, company_id=owner.company_id
    ).first()
    if user is None or user.role == "Owner":
        return jsonify({"error": "Team member not found"}), 404

    token = secrets.token_urlsafe(32)
    user.password_reset_hash = _hash_token(token)
    user.password_reset_expires_at = datetime.utcnow() + RESET_LIFETIME
    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        log.exception("Error creating password reset for user %s", user_id)
        return jsonify({"error": "Could not create password reset link"}), 500

    reset_url = (
        f"{current_app.config['FRONTEND_URL']}/reset-password"
        f"?token={token}"
    )
    return jsonify(
        {
            "reset_url": reset_url,
            "expires_at": user.password_reset_expires_at.isoformat() + "Z",
        }
    )


@auth_bp.route("/auth/password-reset/request", methods=["POST"])
@limiter.limit("5 per hour")
def request_password_reset():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "A valid email address is required"}), 400
    try:
        email = _email(data.get("email"))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    smtp_username = current_app.config["SMTP_USERNAME"]
    smtp_password = current_app.config["SMTP_PASSWORD"]
    if (
        not current_app.config["SMTP_HOST"]
        or not current_app.config["SMTP_FROM_EMAIL"]
        or bool(smtp_username) != bool(smtp_password)
    ):
        return jsonify({"error": "Password recovery email is not configured"}), 503

    response = {
        "message": (
            "If an account exists for that email, password reset instructions "
            "will be sent."
        )
    }
    user = User.query.filter_by(email=email, is_active=True).first()
    if user is None:
        return jsonify(response), 202

    token = secrets.token_urlsafe(32)
    user.password_reset_hash = _hash_token(token)
    user.password_reset_expires_at = datetime.utcnow() + RESET_LIFETIME
    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        log.exception("Error creating self-service password reset")
        return jsonify({"error": "Could not request a password reset"}), 500

    reset_url = (
        f"{current_app.config['FRONTEND_URL']}/reset-password"
        f"?token={token}"
    )
    try:
        send_password_reset_email(user.email, reset_url)
    except (OSError, smtplib.SMTPException):
        log.exception("Password reset email delivery failed for user %s", user.id)
        user.password_reset_hash = None
        user.password_reset_expires_at = None
        try:
            db.session.commit()
        except SQLAlchemyError:
            db.session.rollback()
            log.exception(
                "Could not revoke undelivered password reset for user %s",
                user.id,
            )
    return jsonify(response), 202


@auth_bp.route("/auth/password-reset", methods=["POST"])
def reset_password():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Request body must be a JSON object"}), 400
    token = data.get("token")
    if not isinstance(token, str) or not token:
        return jsonify({"error": "Password reset token is required"}), 400
    try:
        password = _password(data.get("password"))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    user = (
        User.query.filter_by(password_reset_hash=_hash_token(token))
        .with_for_update()
        .first()
    )
    if (
        user is None
        or user.password_reset_expires_at is None
        or user.password_reset_expires_at <= datetime.utcnow()
    ):
        return jsonify({"error": "Password reset link is invalid or expired"}), 400

    user.password_hash = generate_password_hash(password)
    user.password_reset_hash = None
    user.password_reset_expires_at = None
    user.token_version += 1
    AuthSession.query.filter_by(user_id=user.id).delete(
        synchronize_session=False
    )
    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        log.exception("Error resetting password for user %s", user.id)
        return jsonify({"error": "Could not reset password"}), 500
    return jsonify({"message": "Password reset successfully"})
