import pytest

from app import create_app
from app.models import db


@pytest.fixture()
def app():
    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-only-secret-with-more-than-32-bytes",
            "JWT_SECRET_KEY": "test-only-secret-with-more-than-32-bytes",
            "JWT_COOKIE_SECURE": False,
            "JWT_COOKIE_SAMESITE": "Lax",
            "CORS_ORIGINS": ["http://localhost:5173"],
            "RATELIMIT_STORAGE_URI": "memory://",
            "SMTP_HOST": "smtp.test",
            "SMTP_PORT": 587,
            "SMTP_USERNAME": "test-user",
            "SMTP_PASSWORD": "test-password",
            "SMTP_FROM_EMAIL": "no-reply@test.invalid",
            "SMTP_USE_TLS": True,
            "SQLALCHEMY_DATABASE_URI": "sqlite://",
            "SQLALCHEMY_TRACK_MODIFICATIONS": False,
        }
    )
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def register_owner(client, company_name="Acme Construction", email="owner@example.com"):
    response = client.post(
        "/api/v1/auth/register",
        headers={"X-Token-Transport": "bearer"},
        json={
            "company_name": company_name,
            "full_name": f"{company_name} Owner",
            "email": email,
            "password": "Strong-Owner-Password-123",
        },
    )
    assert response.status_code == 201, response.get_json()
    return {
        "Authorization": f"Bearer {response.json['access_token']}"
    }, response.json["user"]
