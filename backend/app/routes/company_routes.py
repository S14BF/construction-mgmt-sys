import logging
from urllib.parse import urlparse

from flask import Blueprint, jsonify, request
from flask_jwt_extended import unset_jwt_cookies
from sqlalchemy import delete, or_, select
from sqlalchemy.exc import SQLAlchemyError

from ..models import (
    AuthSession,
    Company,
    Document,
    DocumentAudit,
    Invite,
    Meeting,
    Notification,
    Project,
    Task,
    TaskTemplate,
    User,
    db,
)
from ..security import current_user, roles_required
from ..storage import DocumentStorageError, delete_document

log = logging.getLogger(__name__)
company_bp = Blueprint("company", __name__)


def _profile_json(company):
    return {
        "id": company.id,
        "name": company.name,
        "logo_url": company.logo_url,
    }


def _profile_values(data):
    if not isinstance(data, dict):
        raise ValueError("Request body must be a JSON object")
    name = data.get("name")
    logo_url = data.get("logo_url")
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 255:
        raise ValueError("Company name is required and must be at most 255 characters")
    if logo_url in (None, ""):
        normalized_logo_url = None
    elif (
        not isinstance(logo_url, str)
        or len(logo_url) > 2048
        or any(ord(character) < 32 for character in logo_url)
    ):
        raise ValueError("Logo URL must be a valid HTTPS image URL")
    else:
        normalized_logo_url = logo_url.strip()
        parsed_url = urlparse(normalized_logo_url)
        if (
            parsed_url.scheme != "https"
            or not parsed_url.hostname
            or parsed_url.username
            or parsed_url.password
        ):
            raise ValueError("Logo URL must be a valid HTTPS image URL")
    return {"name": name.strip(), "logo_url": normalized_logo_url}


@company_bp.route("/company/profile", methods=["GET"])
@roles_required("Owner", "Architect", "Sales")
def get_company_profile():
    return jsonify(_profile_json(current_user().company))


@company_bp.route("/company/profile", methods=["PUT"])
@roles_required("Owner")
def update_company_profile():
    try:
        values = _profile_values(request.get_json(silent=True))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    company = current_user().company
    company.name = values["name"]
    company.logo_url = values["logo_url"]
    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        log.exception("Could not update company profile %s", company.id)
        return jsonify({"error": "Could not save company profile"}), 500
    return jsonify(_profile_json(company))


@company_bp.route("/company/data", methods=["DELETE"])
@roles_required("Owner")
def delete_company_data():
    owner = current_user()
    company_id = owner.company_id
    company_name = owner.company.name
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict) or payload.get("confirmation") != company_name:
        return jsonify({"error": "Type the exact company name to confirm deletion"}), 400

    project_ids = select(Project.project_id).where(Project.company_id == company_id)
    meeting_ids = select(Meeting.id).where(Meeting.company_id == company_id)
    user_ids = select(User.id).where(User.company_id == company_id)
    documents = Document.query.filter(
        or_(
            Document.company_id == company_id,
            Document.project_id.in_(project_ids),
        )
    ).all()
    document_ids = [document.id for document in documents]

    try:
        for document in documents:
            if document.storage_key:
                delete_document(document.storage_key)
    except DocumentStorageError:
        db.session.rollback()
        log.exception("Could not remove stored files for company %s", company_id)
        return jsonify({"error": "Company files could not be deleted"}), 503

    try:
        db.session.execute(
            delete(DocumentAudit).where(
                or_(
                    DocumentAudit.company_id == company_id,
                    DocumentAudit.actor_id.in_(user_ids),
                    DocumentAudit.project_id.in_(project_ids),
                    DocumentAudit.document_id.in_(document_ids or [-1]),
                )
            )
        )
        db.session.execute(
            delete(Document).where(
                or_(
                    Document.company_id == company_id,
                    Document.project_id.in_(project_ids),
                )
            )
        )
        db.session.execute(
            delete(Notification).where(
                or_(
                    Notification.company_id == company_id,
                    Notification.meeting_id.in_(meeting_ids),
                )
            )
        )
        db.session.execute(delete(Meeting).where(Meeting.company_id == company_id))
        db.session.execute(
            delete(Task).where(
                or_(
                    Task.company_id == company_id,
                    Task.project_id.in_(project_ids),
                )
            )
        )
        db.session.execute(delete(Project).where(Project.company_id == company_id))
        db.session.execute(
            delete(TaskTemplate).where(TaskTemplate.company_id == company_id)
        )
        db.session.execute(delete(Invite).where(Invite.company_id == company_id))
        db.session.execute(
            delete(AuthSession).where(AuthSession.user_id.in_(user_ids))
        )
        db.session.execute(delete(User).where(User.company_id == company_id))
        db.session.execute(delete(Company).where(Company.id == company_id))
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        log.exception("Could not delete company data for company %s", company_id)
        return jsonify({"error": "Company data could not be deleted"}), 500

    response = jsonify({"message": "Company and its data were deleted"})
    unset_jwt_cookies(response)
    return response
