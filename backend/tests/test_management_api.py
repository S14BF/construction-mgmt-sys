from datetime import date, datetime, timedelta
import hashlib
import smtplib
from io import BytesIO
from unittest.mock import Mock
from urllib.parse import parse_qs, urlparse

import pytest

from app import create_app
from app.defaults import DEFAULT_TASK_TEMPLATES
from app.models import (
    Company,
    Document,
    DocumentAudit,
    Invite,
    Meeting,
    Notification,
    Project,
    Task,
    User,
    db,
)
from conftest import register_owner

API = "/api/v1"
PROJECT = {
    "project_name": "Test Project",
    "location": "Pune",
    "project_type": "Residential",
    "sponsor": "Test Client",
    "budget": 100000,
    "project_area": 1200,
    "start_date": "2026-01-01",
    "end_date": "2026-12-31",
}


def test_health_check_and_production_configuration(app):
    assert app.test_client().get("/healthz").json == {"status": "ok"}
    with pytest.raises(RuntimeError, match="Invalid production configuration"):
        create_app({"APP_ENV": "production"})
    production_app = create_app(
        {
            "APP_ENV": "production",
            "DEBUG": False,
            "SECRET_KEY": "production-test-secret-with-at-least-32-characters",
            "SQLALCHEMY_DATABASE_URI": (
                "mysql+pymysql://deploy-user:production-db-test-secret-123456"
                "@db.production.invalid/construction_mgmt"
            ),
            "JWT_COOKIE_SECURE": True,
            "FRONTEND_URL": "https://app.production.invalid",
            "CORS_ORIGINS": ["https://app.production.invalid"],
            "RATELIMIT_STORAGE_URI": (
                "rediss://rate-limiter:redis-test-secret-123456"
                "@redis.production.invalid:6380/0"
            ),
            "SMTP_HOST": "mail.production.invalid",
            "SMTP_PORT": 587,
            "SMTP_FROM_EMAIL": "no-reply@production.invalid",
            "SMTP_USE_TLS": True,
            "DOCUMENT_STORAGE_PROVIDER": "s3",
            "S3_ENDPOINT_URL": "https://objects.production.invalid",
            "S3_BUCKET": "private-documents",
            "S3_ACCESS_KEY_ID": "test-access-key",
            "S3_SECRET_ACCESS_KEY": "test-secret-key",
        }
    )
    assert production_app.config["APP_ENV"] == "production"
    assert production_app.config["DEBUG"] is False


def company_client(app, company, email):
    client = app.test_client()
    headers, user = register_owner(client, company, email)
    client.environ_base["HTTP_AUTHORIZATION"] = headers["Authorization"]
    return client, headers, user


def add_project(client, headers, data=PROJECT):
    return client.post(
        f"{API}/schedule/add_project", headers=headers, json=data
    )


def test_project_templates_and_tenant_scope(app):
    owner_a, headers_a, user_a = company_client(
        app, "Company A", "owner-a@example.com"
    )
    owner_b, headers_b, _user_b = company_client(
        app, "Company B", "owner-b@example.com"
    )
    templates_a = owner_a.get(f"{API}/task-templates", headers=headers_a).json
    templates_b = owner_b.get(f"{API}/task-templates", headers=headers_b).json
    assert len(templates_a) == len(DEFAULT_TASK_TEMPLATES)
    assert len(templates_b) == len(DEFAULT_TASK_TEMPLATES)
    custom_template = owner_a.post(
        f"{API}/task-templates",
        headers=headers_a,
        json={"task_name": "Foundation", "phase": "Structure"},
    )
    assert custom_template.status_code == 201
    custom_template_id = custom_template.json["task_template_id"]
    assert owner_b.put(
        f"{API}/task-templates/{custom_template_id}",
        headers=headers_b,
        json={"task_name": "Changed", "phase": "Structure"},
    ).status_code == 404
    assert owner_b.delete(
        f"{API}/task-templates/{custom_template_id}", headers=headers_b
    ).status_code == 404

    project_b = add_project(owner_b, headers_b, PROJECT)
    assert project_b.status_code == 201
    project_b_id = project_b.json["project_id"]
    tasks_b = owner_b.get(f"{API}/project_status/{project_b_id}")
    assert tasks_b.status_code == 200
    task_b_id = tasks_b.json["tasks"][0]["task_id"]

    response = owner_a.get(
        f"{API}/project_details", query_string={"project": project_b_id}
    )
    assert response.status_code == 404
    assert owner_a.put(
        f"{API}/update_project/{project_b_id}", headers=headers_a, json=PROJECT
    ).status_code == 404
    assert owner_a.delete(
        f"{API}/delete_project/{project_b_id}", headers=headers_a
    ).status_code == 404
    assert owner_a.get(f"{API}/tasks/{project_b_id}", headers=headers_a).status_code == 404
    assert owner_a.get(
        f"{API}/project_status/{project_b_id}", headers=headers_a
    ).status_code == 404
    assert owner_a.put(
        f"{API}/update_task/{task_b_id}",
        headers=headers_a,
        json={"completed": True},
    ).status_code == 404
    assert owner_a.delete(
        f"{API}/delete_task/{task_b_id}", headers=headers_a
    ).status_code == 404

    project_a = add_project(
        owner_a,
        headers_a,
        {**PROJECT, "project_name": "A Project", "company_id": user_a["company"]["id"] + 1},
    )
    assert project_a.status_code == 201
    project_a_id = project_a.json["project_id"]
    tasks_a = owner_a.get(f"{API}/project_status/{project_a_id}").json["tasks"]
    assert any(task["task_name"] == "Foundation" for task in tasks_a)
    assert owner_a.get(f"{API}/projects_list").json[0]["project_id"] == project_a_id
    assert owner_b.get(f"{API}/projects_list").json[0]["project_id"] == project_b_id

    unchanged = owner_b.get(
        f"{API}/project_details", query_string={"project": project_b_id}
    )
    assert unchanged.status_code == 200
    assert unchanged.json["project_name"] == PROJECT["project_name"]
    assert owner_b.get(
        f"{API}/project_status/{project_b_id}"
    ).json["total_tasks"] == len(templates_b)


def test_company_profile_is_owner_editable_and_tenant_scoped(app):
    owner_a, headers_a, user_a = company_client(
        app, "Profile A", "profile-a@example.com"
    )
    owner_b, headers_b, _user_b = company_client(
        app, "Profile B", "profile-b@example.com"
    )

    updated = owner_a.put(
        f"{API}/company/profile",
        headers=headers_a,
        json={"name": "Profile A Updated", "logo_url": "https://example.com/logo.png"},
    )
    assert updated.status_code == 200
    assert updated.json["id"] == user_a["company"]["id"]
    assert updated.json["name"] == "Profile A Updated"
    assert updated.json["logo_url"] == "https://example.com/logo.png"
    assert owner_b.get(
        f"{API}/company/profile", headers=headers_b
    ).json["name"] == "Profile B"
    assert owner_a.put(
        f"{API}/company/profile",
        headers=headers_a,
        json={"name": "Bad URL", "logo_url": "http://example.com/logo.png"},
    ).status_code == 400
    assert owner_a.get(
        f"{API}/company/profile", headers=headers_a
    ).json["name"] == "Profile A Updated"


def test_owner_can_delete_company_data_without_affecting_other_companies(
    app, tmp_path
):
    owner_a, headers_a, user_a = company_client(
        app, "Delete A", "delete-a@example.com"
    )
    owner_b, headers_b, user_b = company_client(
        app, "Keep B", "keep-b@example.com"
    )
    app.config["DOCUMENT_STORAGE_LOCAL_ROOT"] = str(tmp_path)

    project_b_response = add_project(owner_b, headers_b)
    assert project_b_response.status_code == 201
    project_b_id = project_b_response.json["project_id"]

    with app.app_context():
        project = Project(
            company_id=user_a["company"]["id"],
            project_name="Private project",
            location="Pune",
            project_type="Residential",
            sponsor="Client",
            budget=100000,
            project_area=1200,
            start_date=date(2026, 1, 1),
            end_date=date(2026, 12, 31),
        )
        meeting = Meeting(
            company_id=user_a["company"]["id"],
            meeting_topic="Private meeting",
            place="Office",
            location="Pune",
            date_time=datetime.utcnow(),
            client_name="Client",
            agenda="Project review",
        )
        db.session.add_all([project, meeting])
        db.session.flush()
        task = Task(
            company_id=user_a["company"]["id"],
            project_id=project.project_id,
            task_name="Private task",
            phase="Planning",
        )
        document = Document(
            company_id=user_a["company"]["id"],
            project_id=project.project_id,
            original_filename="private.pdf",
            storage_key=f"{user_a['company']['id']}/{project.project_id}/random.pdf",
            content_type="application/pdf",
            uploaded_by_id=user_a["id"],
            role="Owner",
            document_name="Other",
            metadata_json={},
        )
        db.session.add_all([task, document])
        db.session.flush()
        notification = Notification(
            company_id=user_a["company"]["id"],
            meeting_id=meeting.id,
            notification_type="meeting",
            recipient="owner@example.com",
            message="Private meeting reminder",
        )
        audit = DocumentAudit(
            document_id=document.id,
            company_id=user_a["company"]["id"],
            project_id=project.project_id,
            actor_id=user_a["id"],
            action="upload",
            document_name="Other",
            original_filename="private.pdf",
        )
        db.session.add_all([notification, audit])
        db.session.commit()
        private_project_id = project.project_id
        private_document_id = document.id
        private_meeting_id = meeting.id
        stored_path = tmp_path.joinpath(*document.storage_key.split("/"))
        stored_path.parent.mkdir(parents=True)
        stored_path.write_bytes(b"%PDF-1.7 private")

    assert owner_a.delete(
        f"{API}/company/data",
        headers=headers_a,
        json={"confirmation": "Wrong name"},
    ).status_code == 400
    deleted = owner_a.delete(
        f"{API}/company/data",
        headers=headers_a,
        json={"confirmation": "Delete A"},
    )
    assert deleted.status_code == 200
    assert not stored_path.exists()
    assert owner_a.get(f"{API}/auth/me", headers=headers_a).status_code == 401
    assert owner_b.get(f"{API}/projects_list").json[0]["project_id"] == project_b_id

    with app.app_context():
        assert db.session.get(Company, user_a["company"]["id"]) is None
        assert db.session.get(Project, private_project_id) is None
        assert db.session.get(Document, private_document_id) is None
        assert db.session.get(Meeting, private_meeting_id) is None
        assert Task.query.filter_by(company_id=user_a["company"]["id"]).count() == 0
        assert DocumentAudit.query.filter_by(company_id=user_a["company"]["id"]).count() == 0
        assert Company.query.filter_by(id=user_b["company"]["id"]).one()


def test_project_writes_and_meetings_are_company_owned(app):
    owner_a, headers_a, user_a = company_client(app, "Alpha", "a@example.com")
    owner_b, headers_b, user_b = company_client(app, "Beta", "b@example.com")

    meeting_date = (datetime.utcnow() + timedelta(days=2)).replace(second=0, microsecond=0)
    meeting_payload = {
        "meeting_topic": "Site review",
        "place": "Office",
        "location": "Pune",
        "date_time": meeting_date.strftime("%Y-%m-%dT%H:%M"),
        "client_name": "Client",
        "agenda": "Review progress",
    }
    response_b = owner_b.post(
        f"{API}/meetings", headers=headers_b, json=meeting_payload
    )
    assert response_b.status_code == 201
    meeting_b = owner_b.get(f"{API}/meetings", headers=headers_b).json[0]

    assert owner_a.get(f"{API}/meetings", headers=headers_a).json == []
    assert owner_a.put(
        f"{API}/meetings/{meeting_b['id']}",
        headers=headers_a,
        json=meeting_payload,
    ).status_code == 404
    assert owner_a.delete(
        f"{API}/meetings/{meeting_b['id']}", headers=headers_a
    ).status_code == 404
    assert owner_a.post(
        f"{API}/meetings", headers=headers_a, json=meeting_payload
    ).status_code == 201

    assert len(owner_a.get(f"{API}/notifications", headers=headers_a).json) == 1
    assert owner_a.post(
        f"{API}/notifications/mark-read", headers=headers_a
    ).json["marked_read"] == 1
    assert owner_b.get(f"{API}/notifications", headers=headers_b).json[0]["read"] is False

    with app.app_context():
        notification = Notification.query.filter_by(
            company_id=user_a["company"]["id"]
        ).one()
        assert notification.meeting.company_id == user_a["company"]["id"]
        assert user_a["company"]["id"] != user_b["company"]["id"]


def test_invites_are_single_use_and_roles_are_enforced(app):
    owner, owner_headers, owner_user = company_client(
        app, "Build Co", "owner@example.com"
    )
    owner_project = add_project(owner, owner_headers).json["project_id"]
    meeting_date = (datetime.utcnow() + timedelta(days=2)).replace(second=0, microsecond=0)
    owner.post(
        f"{API}/meetings",
        headers=owner_headers,
        json={
            "meeting_topic": "Review",
            "place": "Office",
            "location": "Pune",
            "date_time": meeting_date.strftime("%Y-%m-%dT%H:%M"),
            "client_name": "Client",
            "agenda": "Review",
        },
    )

    invite = owner.post(
        f"{API}/auth/invites",
        headers=owner_headers,
        json={"email": "architect@example.com", "role": "Architect"},
    )
    assert invite.status_code == 201
    token = parse_qs(urlparse(invite.json["invite_url"]).query)["token"][0]

    architect = app.test_client()
    accept = architect.post(
        f"{API}/auth/invites/accept",
        headers={"X-Token-Transport": "bearer"},
        json={
            "token": token,
            "full_name": "A. Architect",
            "password": "Strong-Architect-Password-123",
        },
    )
    assert accept.status_code == 200
    architect_headers = {"Authorization": f"Bearer {accept.json['access_token']}"}
    architect.environ_base["HTTP_AUTHORIZATION"] = architect_headers["Authorization"]
    assert accept.json["user"]["role"] == "Architect"
    assert accept.json["user"]["company"]["id"] == owner_user["company"]["id"]

    reuse = app.test_client().post(
        f"{API}/auth/invites/accept",
        json={
            "token": token,
            "full_name": "Another User",
            "password": "Strong-Another-Password-123",
        },
    )
    assert reuse.status_code == 400

    expired_invite = owner.post(
        f"{API}/auth/invites",
        headers=owner_headers,
        json={"email": "expired@example.com", "role": "Sales"},
    )
    expired_token = parse_qs(urlparse(expired_invite.json["invite_url"]).query)["token"][0]
    with app.app_context():
        invite_record = Invite.query.filter_by(
            token_hash=hashlib.sha256(expired_token.encode("utf-8")).hexdigest()
        ).one()
        invite_record.expires_at = datetime.utcnow() - timedelta(seconds=1)
        db.session.commit()
    assert app.test_client().post(
        f"{API}/auth/invites/accept",
        json={
            "token": expired_token,
            "full_name": "Expired User",
            "password": "Strong-Expired-Password-123",
        },
    ).status_code == 400

    assert architect.get(f"{API}/projects_list").status_code == 200
    assert architect.get(f"{API}/meetings").status_code == 200
    assert architect.get(f"{API}/project_status/{owner_project}").status_code == 403
    assert architect.put(
        f"{API}/update_project/{owner_project}", json=PROJECT
    ).status_code == 403
    assert architect.post(
        f"{API}/auth/invites",
        json={"email": "another@example.com", "role": "Sales"},
    ).status_code == 403
    assert architect.post(f"{API}/predict", json={}).status_code == 403
    assert architect.post(f"{API}/auth/change-password", json={}).status_code == 400


def test_document_categories_are_company_and_role_scoped(app):
    owner_a, headers_a, user_a = company_client(app, "Docs A", "docs-a@example.com")
    owner_b, headers_b, user_b = company_client(app, "Docs B", "docs-b@example.com")
    project_a_id = add_project(owner_a, headers_a).json["project_id"]
    project_b_id = add_project(owner_b, headers_b).json["project_id"]
    invite = owner_a.post(
        f"{API}/auth/invites",
        headers=headers_a,
        json={"email": "arch-docs@example.com", "role": "Architect"},
    )
    token = parse_qs(urlparse(invite.json["invite_url"]).query)["token"][0]
    architect = app.test_client()
    accept = architect.post(
        f"{API}/auth/invites/accept",
        headers={"X-Token-Transport": "bearer"},
        json={
            "token": token,
            "full_name": "Architect",
            "password": "Strong-Architect-Password-123",
        },
    )
    architect_headers = {"Authorization": f"Bearer {accept.json['access_token']}"}
    architect.environ_base["HTTP_AUTHORIZATION"] = architect_headers["Authorization"]

    with app.app_context():
        db.session.add_all(
            [
                Document(
                    company_id=user_a["company"]["id"],
                    project_id=project_a_id,
                    original_filename="design.pdf",
                    storage_key=f"{user_a['company']['id']}/{project_a_id}/design-random.pdf",
                    content_type="application/pdf",
                    uploaded_by_id=user_a["id"],
                    role="Architect",
                    document_name="Design Draft",
                    metadata_json={},
                ),
                Document(
                    company_id=user_a["company"]["id"],
                    project_id=project_a_id,
                    original_filename="sales.pdf",
                    storage_key=f"{user_a['company']['id']}/{project_a_id}/sales-random.pdf",
                    content_type="application/pdf",
                    role="Sales",
                    document_name="Sale Deed",
                    metadata_json={},
                ),
                Document(
                    company_id=user_b["company"]["id"],
                    project_id=project_b_id,
                    original_filename="other.pdf",
                    storage_key=f"{user_b['company']['id']}/{project_b_id}/other-random.pdf",
                    content_type="application/pdf",
                    role="Architect",
                    document_name="Other Design",
                    metadata_json={},
                ),
            ]
        )
        db.session.commit()
        own_design = Document.query.filter_by(
            company_id=user_a["company"]["id"], role="Architect"
        ).one()
        other_category = Document.query.filter_by(
            company_id=user_a["company"]["id"], role="Sales"
        ).one()
        other_company = Document.query.filter_by(
            company_id=user_b["company"]["id"]
        ).one()
        own_design_id = own_design.id
        other_category_id = other_category.id
        other_company_id = other_company.id

    docs = architect.get(f"{API}/api/documents").json
    assert [item["document_name"] for item in docs] == ["Design Draft"]
    assert architect.get(
        f"{API}/documents/{other_category_id}/signed-url"
    ).status_code == 404
    assert other_company_id not in {
        item["id"] for item in owner_a.get(f"{API}/api/documents", headers=headers_a).json
    }
    assert architect.delete(
        f"{API}/api/delete/{other_category_id}",
        headers=architect_headers,
    ).status_code == 404
    assert owner_a.get(f"{API}/api/documents", headers=headers_a).status_code == 200
    assert owner_b.delete(
        f"{API}/api/delete/{own_design_id}", headers=headers_b
    ).status_code == 404
    assert owner_a.delete(
        f"{API}/api/delete/{other_company_id}", headers=headers_a
    ).status_code == 404


def test_document_uploads_are_private_project_scoped_and_audited(app, tmp_path):
    owner_a, headers_a, owner_user = company_client(
        app, "Private Docs A", "private-docs-a@example.com"
    )
    owner_b, headers_b, _owner_b_user = company_client(
        app, "Private Docs B", "private-docs-b@example.com"
    )
    project_a_id = add_project(owner_a, headers_a).json["project_id"]
    project_b_id = add_project(owner_b, headers_b).json["project_id"]
    app.config["DOCUMENT_STORAGE_LOCAL_ROOT"] = str(tmp_path)

    def upload(client, project_id, filename, content, document_name="Design Draft"):
        return client.post(
            f"{API}/documents",
            headers=headers_a,
            data={
                "project_id": str(project_id),
                "role": "Architect",
                "document": document_name,
                "file": (BytesIO(content), filename),
            },
            content_type="multipart/form-data",
        )

    assert upload(owner_a, project_b_id, "foreign.pdf", b"%PDF-1.7").status_code == 404
    assert upload(owner_a, project_a_id, "fake.pdf", b"not a PDF").status_code == 400
    assert upload(
        owner_a, project_a_id, "mismatch.pdf", b"\x89PNG\r\n\x1a\n" + b"\x00" * 4 + b"IHDR"
    ).status_code == 400

    pdf_content = b"%PDF-1.7\n1 0 obj\n<<>>\nendobj\n%%EOF"
    response = upload(owner_a, project_a_id, "design draft.pdf", pdf_content)
    assert response.status_code == 201, response.get_json()
    png_content = b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\x0dIHDR"
    jpeg_content = b"\xff\xd8\xff\xe0jpeg content"
    assert upload(
        owner_a, project_a_id, "final-design.png", png_content, "Final Design"
    ).status_code == 201
    assert upload(
        owner_a, project_a_id, "sanction.jpg", jpeg_content, "Sanctional Plan"
    ).status_code == 201
    document_id = response.json["id"]
    with app.app_context():
        document = db.session.get(Document, document_id)
        assert document.project_id == project_a_id
        assert document.company_id == owner_user["company"]["id"]
        assert document.original_filename == "design draft.pdf"
        assert "design draft.pdf" not in document.storage_key
        stored_path = tmp_path.joinpath(*document.storage_key.split("/"))
        assert stored_path.read_bytes() == pdf_content
        upload_audit = DocumentAudit.query.filter_by(
            document_id=document_id, action="upload"
        ).one()
        assert upload_audit.actor_id == owner_user["id"]
        assert upload_audit.original_filename == "design draft.pdf"

    assert owner_b.get(
        f"{API}/documents/{document_id}/signed-url", headers=headers_b
    ).status_code == 404
    assert app.test_client().get(f"{API}/documents").status_code == 401
    assert owner_a.get(
        f"{API}/documents", headers=headers_a, query_string={"project_id": project_b_id}
    ).status_code == 404
    assert owner_a.delete(
        f"{API}/delete_project/{project_a_id}", headers=headers_a
    ).status_code == 409

    listing = owner_a.get(
        f"{API}/documents",
        headers=headers_a,
        query_string={"project_id": project_a_id},
    )
    assert listing.status_code == 200
    assert listing.json[0]["original_filename"] == "design draft.pdf"

    signed = owner_a.get(
        f"{API}/documents/{document_id}/signed-url",
        headers=headers_a,
        query_string={"disposition": "inline"},
    )
    assert signed.status_code == 200
    signed_url = urlparse(signed.json["url"])
    signed_file = app.test_client().get(f"{signed_url.path}?{signed_url.query}")
    assert signed_file.status_code == 200
    assert signed_file.data == pdf_content
    assert "inline" in signed_file.headers["Content-Disposition"]
    signed_file.close()

    download = owner_a.get(
        f"{API}/documents/{document_id}/signed-url",
        headers=headers_a,
        query_string={"disposition": "attachment"},
    )
    download_url = urlparse(download.json["url"])
    downloaded_file = app.test_client().get(
        f"{download_url.path}?{download_url.query}"
    )
    assert downloaded_file.status_code == 200
    assert "attachment" in downloaded_file.headers["Content-Disposition"]
    downloaded_file.close()
    assert app.test_client().get(
        f"{signed_url.path}?{signed_url.query}x"
    ).status_code == 403

    deleted = owner_a.delete(
        f"{API}/documents/{document_id}", headers=headers_a
    )
    assert deleted.status_code == 204
    assert not stored_path.exists()
    with app.app_context():
        delete_audit = DocumentAudit.query.filter_by(
            action="delete", original_filename="design draft.pdf"
        ).one()
        assert delete_audit.actor_id == owner_user["id"]
        assert delete_audit.project_id == project_a_id
        assert DocumentAudit.query.filter_by(
            action="upload", original_filename="design draft.pdf"
        ).count() == 1


def test_document_upload_rejects_files_over_ten_megabytes(app):
    owner, headers, _user = company_client(app, "Size Limit", "size@example.com")
    project_id = add_project(owner, headers).json["project_id"]
    response = owner.post(
        f"{API}/documents",
        headers=headers,
        data={
            "project_id": str(project_id),
            "role": "Architect",
            "document": "Design Draft",
            "file": (BytesIO(b"%PDF-" + b"x" * (10 * 1024 * 1024)), "large.pdf"),
        },
        content_type="multipart/form-data",
    )
    assert response.status_code == 413


def test_s3_documents_use_private_objects_and_short_lived_signed_urls(
    app, monkeypatch
):
    owner, headers, _user = company_client(app, "S3 Docs", "s3-docs@example.com")
    project_id = add_project(owner, headers).json["project_id"]
    fake_client = Mock()
    fake_client.generate_presigned_url.return_value = (
        "https://storage.example.test/signed-object"
    )
    monkeypatch.setattr("app.storage.boto3.client", lambda *_args, **_kwargs: fake_client)
    app.config.update(
        DOCUMENT_STORAGE_PROVIDER="s3",
        S3_ENDPOINT_URL="https://storage.example.test",
        S3_BUCKET="private-documents",
        S3_ACCESS_KEY_ID="test-access-key",
        S3_SECRET_ACCESS_KEY="test-secret-key",
        S3_REGION="auto",
    )

    response = owner.post(
        f"{API}/documents",
        headers=headers,
        data={
            "project_id": str(project_id),
            "role": "Architect",
            "document": "Design Draft",
            "file": (BytesIO(b"%PDF-1.7\n%%EOF"), "signed.pdf"),
        },
        content_type="multipart/form-data",
    )
    assert response.status_code == 201, response.get_json()
    put_args = fake_client.put_object.call_args.kwargs
    assert put_args["Bucket"] == "private-documents"
    assert put_args["ContentType"] == "application/pdf"
    assert "ACL" not in put_args
    assert "signed.pdf" not in put_args["Key"]

    signed = owner.get(
        f"{API}/documents/{response.json['id']}/signed-url",
        headers=headers,
        query_string={"disposition": "attachment"},
    )
    assert signed.status_code == 200
    assert signed.json["url"] == "https://storage.example.test/signed-object"
    signing_args = fake_client.generate_presigned_url.call_args.kwargs
    assert signing_args["ExpiresIn"] == 300
    assert signing_args["Params"]["Bucket"] == "private-documents"
    assert signing_args["Params"]["ResponseContentDisposition"].startswith(
        "attachment;"
    )

    deleted = owner.delete(
        f"{API}/documents/{response.json['id']}", headers=headers
    )
    assert deleted.status_code == 204
    fake_client.delete_object.assert_called_once_with(
        Bucket="private-documents", Key=put_args["Key"]
    )


def test_cookie_csrf_refresh_logout_and_single_use_password_reset(app):
    owner = app.test_client()
    registered = owner.post(
        f"{API}/auth/register",
        json={
            "company_name": "Cookie Co",
            "full_name": "Cookie Owner",
            "email": "cookie@example.com",
            "password": "Strong-Cookie-Password-123",
        },
    )
    assert registered.status_code == 201
    access_cookie = owner.get_cookie("access_token_cookie")
    assert access_cookie and access_cookie.http_only
    assert owner.get(f"{API}/auth/me").status_code == 200

    assert owner.post(f"{API}/auth/refresh").status_code == 401
    refresh_csrf = owner.get_cookie("csrf_refresh_token").value
    refreshed = owner.post(
        f"{API}/auth/refresh", headers={"X-CSRF-TOKEN": refresh_csrf}
    )
    assert refreshed.status_code == 200
    access_csrf = owner.get_cookie("csrf_access_token").value
    assert owner.post(
        f"{API}/auth/logout", headers={"X-CSRF-TOKEN": access_csrf}
    ).status_code == 200
    assert owner.get(f"{API}/auth/me").status_code == 401

    owner, headers, _user = company_client(
        app, "Reset Co", "reset-owner@example.com"
    )
    invite = owner.post(
        f"{API}/auth/invites",
        headers=headers,
        json={"email": "reset-user@example.com", "role": "Sales"},
    )
    token = parse_qs(urlparse(invite.json["invite_url"]).query)["token"][0]
    staff_client = app.test_client()
    staff_response = staff_client.post(
        f"{API}/auth/invites/accept",
        headers={"X-Token-Transport": "bearer"},
        json={
            "token": token,
            "full_name": "Sales User",
            "password": "Strong-Sales-Password-123",
        },
    )
    user_id = staff_response.json["user"]["id"]
    reset = owner.post(
        f"{API}/auth/users/{user_id}/password-reset", headers=headers
    )
    reset_token = parse_qs(urlparse(reset.json["reset_url"]).query)["token"][0]
    reset_payload = {"token": reset_token, "password": "Strong-New-Password-123"}
    outsider, outsider_headers, _ = company_client(
        app, "Unrelated", "unrelated@example.com"
    )
    assert outsider.post(
        f"{API}/auth/users/{user_id}/password-reset", headers=outsider_headers
    ).status_code == 404
    assert owner.post(f"{API}/auth/password-reset", json=reset_payload).status_code == 200
    assert owner.post(f"{API}/auth/password-reset", json=reset_payload).status_code == 400

    login = app.test_client().post(
        f"{API}/auth/login",
        headers={"X-Token-Transport": "bearer"},
        json={"email": "reset-user@example.com", "password": reset_payload["password"]},
    )
    assert login.status_code == 200


def test_self_service_password_reset_is_non_enumerating_and_sends_link(
    app, monkeypatch
):
    client = app.test_client()
    headers, _user = register_owner(client, "Reset Co", "reset-owner@example.com")
    send_email = Mock()
    monkeypatch.setattr(
        "app.routes.auth_routes.send_password_reset_email", send_email
    )

    known_email = app.test_client().post(
        f"{API}/auth/password-reset/request",
        json={"email": " RESET-OWNER@example.com "},
    )
    unknown_email = app.test_client().post(
        f"{API}/auth/password-reset/request",
        json={"email": "unknown@example.com"},
    )
    assert known_email.status_code == unknown_email.status_code == 202
    assert known_email.json == unknown_email.json
    send_email.assert_called_once()

    reset_url = send_email.call_args.args[1]
    token = parse_qs(urlparse(reset_url).query)["token"][0]
    reset = app.test_client().post(
        f"{API}/auth/password-reset",
        json={"token": token, "password": "Strong-Reset-Password-123"},
    )
    assert reset.status_code == 200
    assert app.test_client().post(
        f"{API}/auth/login",
        headers={"X-Token-Transport": "bearer"},
        json={
            "email": "reset-owner@example.com",
            "password": "Strong-Reset-Password-123",
        },
    ).status_code == 200

    send_email.side_effect = smtplib.SMTPException("mail unavailable")
    failed_delivery = app.test_client().post(
        f"{API}/auth/password-reset/request",
        json={"email": "reset-owner@example.com"},
    )
    assert failed_delivery.status_code == 202
    with app.app_context():
        user = User.query.filter_by(email="reset-owner@example.com").one()
        assert user.password_reset_hash is None
        assert user.password_reset_expires_at is None


def test_password_reset_request_requires_configured_email(app):
    app.config["SMTP_USERNAME"] = "reset@example.com"
    app.config["SMTP_PASSWORD"] = ""
    response = app.test_client().post(
        f"{API}/auth/password-reset/request",
        json={"email": "unknown@example.com"},
    )
    assert response.status_code == 503
    assert response.json["error"] == "Password recovery email is not configured"


def test_mobile_bearer_tokens_rotate_and_change_password_revokes_sessions(app):
    client = app.test_client()
    registration = client.post(
        f"{API}/auth/register",
        headers={"X-Token-Transport": "bearer"},
        json={
            "company_name": "Mobile Co",
            "full_name": "Mobile Owner",
            "email": "mobile@example.com",
            "password": "Strong-Mobile-Password-123",
        },
    )
    old_refresh = registration.json["refresh_token"]
    refresh_headers = {
        "Authorization": f"Bearer {old_refresh}",
        "X-Token-Transport": "bearer",
    }
    refreshed = client.post(f"{API}/auth/refresh", headers=refresh_headers)
    assert refreshed.status_code == 200
    assert refreshed.json["access_token"]
    assert refreshed.json["refresh_token"] != old_refresh
    assert client.post(f"{API}/auth/refresh", headers=refresh_headers).status_code == 401

    new_access = refreshed.json["access_token"]
    changed = client.post(
        f"{API}/auth/change-password",
        headers={
            "Authorization": f"Bearer {new_access}",
            "X-Token-Transport": "bearer",
        },
        json={
            "current_password": "Strong-Mobile-Password-123",
            "new_password": "Strong-Mobile-Password-456",
        },
    )
    assert changed.status_code == 200
    assert client.get(
        f"{API}/auth/me", headers={"Authorization": f"Bearer {new_access}"}
    ).status_code == 401
    assert client.get(
        f"{API}/auth/me",
        headers={"Authorization": f"Bearer {changed.json['access_token']}"},
    ).status_code == 200


def test_login_rate_limit(client):
    payload = {"email": "unknown@example.com", "password": "not-a-password"}
    responses = [client.post(f"{API}/auth/login", json=payload) for _ in range(6)]
    assert [response.status_code for response in responses[:5]] == [401] * 5
    assert responses[5].status_code == 429


def test_unauthenticated_api_access_is_rejected(client):
    assert client.get(f"{API}/projects_list").status_code == 401
    assert client.post(f"{API}/notifications/mark-read").status_code == 401
    assert client.get(f"{API}/api/documents").status_code == 401
