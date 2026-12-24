import logging
from datetime import timedelta
from urllib.parse import urlparse

from flask import Flask, jsonify
from flask_cors import CORS
from flask_migrate import Migrate
from flask_limiter.errors import RateLimitExceeded
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError, SQLAlchemyError
from werkzeug.exceptions import RequestEntityTooLarge

from .config import Config
from .extensions import jwt, limiter
from .models import AuthSession, User, db

migrate = Migrate()


def _is_placeholder(value):
    if not isinstance(value, str):
        return True
    normalized = value.strip().lower()
    return (
        not normalized
        or "<" in normalized
        or ">" in normalized
        or "replace-with" in normalized
        or any(
            domain in normalized
            for domain in ("example.com", "example.net", "example.org")
        )
        or normalized
        in {
            "db_user",
            "db_password",
            "db_host",
            "password",
            "changeme",
            "change-me",
        }
    )


def _validate_production_config(app):
    if app.config["APP_ENV"] != "production":
        return

    errors = []
    secret_key = app.config.get("SECRET_KEY")
    if _is_placeholder(secret_key) or len(secret_key) < 32:
        errors.append("SECRET_KEY must contain at least 32 characters")
    if app.config.get("DEBUG"):
        errors.append("DEBUG must be disabled")
    database_uri = app.config.get("SQLALCHEMY_DATABASE_URI")
    try:
        database_url = make_url(database_uri)
    except (ArgumentError, TypeError):
        database_url = None
    if database_url is None or database_url.drivername != "mysql+pymysql":
        errors.append("DATABASE_URL must use the mysql+pymysql driver")
    elif (
        _is_placeholder(database_url.username)
        or _is_placeholder(database_url.password)
        or _is_placeholder(database_url.host)
        or _is_placeholder(database_url.database)
        or database_url.host.lower() in {"localhost", "127.0.0.1", "::1"}
    ):
        errors.append("DATABASE_URL must contain real remote MySQL credentials")
    if not app.config["JWT_COOKIE_SECURE"]:
        errors.append("JWT_COOKIE_SECURE must be enabled")

    if (
        _is_placeholder(app.config["SMTP_HOST"])
        or _is_placeholder(app.config["SMTP_FROM_EMAIL"])
        or "@" not in app.config["SMTP_FROM_EMAIL"]
    ):
        errors.append("SMTP_HOST and SMTP_FROM_EMAIL must be configured")
    if not 1 <= app.config["SMTP_PORT"] <= 65535:
        errors.append("SMTP_PORT must be between 1 and 65535")
    if not app.config["SMTP_USE_TLS"]:
        errors.append("SMTP_USE_TLS must be enabled")
    if bool(app.config["SMTP_USERNAME"]) != bool(app.config["SMTP_PASSWORD"]):
        errors.append("SMTP_USERNAME and SMTP_PASSWORD must be configured together")

    frontend_url = app.config["FRONTEND_URL"]
    frontend = urlparse(frontend_url)
    if (
        frontend.scheme != "https"
        or not frontend.hostname
        or _is_placeholder(frontend.hostname)
        or frontend.username
        or frontend.password
        or frontend.path
        or frontend.query
        or frontend.fragment
        or frontend_url not in app.config["CORS_ORIGINS"]
    ):
        errors.append("FRONTEND_URL must be HTTPS and included in CORS_ORIGINS")

    origins = app.config["CORS_ORIGINS"]
    if not origins or "*" in origins:
        errors.append("CORS_ORIGINS must contain explicit HTTPS origins")
    else:
        for origin in origins:
            parsed_origin = urlparse(origin)
            if (
                parsed_origin.scheme != "https"
                or not parsed_origin.hostname
                or _is_placeholder(parsed_origin.hostname)
                or parsed_origin.username
                or parsed_origin.password
                or parsed_origin.path
                or parsed_origin.query
                or parsed_origin.fragment
            ):
                errors.append("CORS_ORIGINS must contain only HTTPS origins")
                break

    limiter_uri = app.config["RATELIMIT_STORAGE_URI"]
    if (
        not isinstance(limiter_uri, str)
        or not limiter_uri.startswith("rediss://")
    ):
        errors.append("RATELIMIT_STORAGE_URI must use TLS-enabled Redis (rediss://)")
    else:
        redis_url = urlparse(limiter_uri)
        if (
            not redis_url.hostname
            or _is_placeholder(redis_url.hostname)
            or _is_placeholder(redis_url.username)
            or _is_placeholder(redis_url.password)
            or "<" in limiter_uri
            or ">" in limiter_uri
        ):
            errors.append("RATELIMIT_STORAGE_URI must contain a configured Redis endpoint")

    if app.config["DOCUMENT_STORAGE_PROVIDER"] != "s3":
        errors.append("DOCUMENT_STORAGE_PROVIDER must use private S3-compatible storage")
    elif not all(
        not _is_placeholder(app.config.get(key))
        for key in ("S3_BUCKET", "S3_ACCESS_KEY_ID", "S3_SECRET_ACCESS_KEY")
    ):
        errors.append("S3 bucket and credentials must be configured")
    else:
        s3_endpoint = urlparse(app.config.get("S3_ENDPOINT_URL") or "")
        if (
            s3_endpoint.scheme != "https"
            or not s3_endpoint.hostname
            or _is_placeholder(s3_endpoint.hostname)
        ):
            errors.append("S3_ENDPOINT_URL must be a configured HTTPS endpoint")

    if errors:
        raise RuntimeError("Invalid production configuration: " + "; ".join(errors))


def create_app(test_config=None):
    app = Flask(__name__, static_folder=None)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)
    _validate_production_config(app)
    logging.basicConfig(
        level=app.config["LOG_LEVEL"],
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )

    app.config.update(
        JWT_SECRET_KEY=app.config["SECRET_KEY"],
        JWT_TOKEN_LOCATION=["cookies", "headers"],
        JWT_COOKIE_CSRF_PROTECT=True,
        JWT_COOKIE_SECURE=app.config["JWT_COOKIE_SECURE"],
        JWT_COOKIE_SAMESITE=app.config["JWT_COOKIE_SAMESITE"],
        JWT_ACCESS_TOKEN_EXPIRES=timedelta(minutes=15),
        JWT_REFRESH_TOKEN_EXPIRES=timedelta(days=30),
    )

    CORS(
        app,
        resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}},
        supports_credentials=True,
    )
    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    limiter.init_app(app)

    @jwt.token_in_blocklist_loader
    def is_token_revoked(_jwt_header, jwt_payload):
        identity = jwt_payload.get("sub", "")
        if not isinstance(identity, str) or not identity.isdigit():
            return True
        user = db.session.get(User, int(identity))
        session = db.session.get(AuthSession, jwt_payload.get("sid"))
        if (
            user is None
            or not user.is_active
            or user.token_version != jwt_payload.get("token_version")
            or session is None
            or session.user_id != user.id
        ):
            return True
        if jwt_payload.get("type") == "refresh":
            return session.refresh_jti != jwt_payload.get("jti")
        return False

    @jwt.unauthorized_loader
    def missing_token(message):
        return jsonify({"error": message}), 401

    @jwt.invalid_token_loader
    def invalid_token(message):
        return jsonify({"error": message}), 401

    @jwt.expired_token_loader
    def expired_token(_jwt_header, _jwt_payload):
        return jsonify({"error": "Authentication token has expired"}), 401

    @jwt.revoked_token_loader
    def revoked_token(_jwt_header, _jwt_payload):
        return jsonify({"error": "Authentication token has been revoked"}), 401

    @app.errorhandler(RateLimitExceeded)
    def rate_limit_exceeded(_error):
        return jsonify({"error": "Too many login attempts. Try again later."}), 429

    @app.errorhandler(RequestEntityTooLarge)
    def request_entity_too_large(_error):
        return jsonify({"error": "Request body exceeds the upload size limit"}), 413

    @app.get("/healthz")
    def health_check():
        try:
            db.session.execute(text("SELECT 1"))
        except SQLAlchemyError:
            db.session.rollback()
            app.logger.exception("Database health check failed")
            return jsonify({"status": "unavailable"}), 503
        return jsonify({"status": "ok"})

    from .routes.auth_routes import auth_bp
    from .routes.company_routes import company_bp
    from .routes.document_routes import document_bp
    from .routes.cost_estimation_routes import cost_estimation_bp
    from .routes.project_routes import project_bp
    from .routes.chatbot_routes import chatbot_bp
    from .routes.meeting_routes import meeting_bp

    for blueprint in (
        auth_bp,
        company_bp,
        document_bp,
        cost_estimation_bp,
        project_bp,
        chatbot_bp,
        meeting_bp,
    ):
        app.register_blueprint(blueprint, url_prefix="/api/v1")

    return app
