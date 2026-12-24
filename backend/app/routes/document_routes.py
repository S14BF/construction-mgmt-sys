import logging
import uuid
from pathlib import PurePosixPath

from flask import (
    Blueprint,
    current_app,
    jsonify,
    redirect,
    request,
    send_file,
    url_for,
)
from itsdangerous import BadSignature, URLSafeTimedSerializer
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from werkzeug.utils import secure_filename

from ..models import Document, DocumentAudit, Project, db
from ..security import current_user, roles_required
from ..storage import (
    DocumentStorageError,
    create_s3_download_url,
    delete_document,
    local_file_path,
    storage_provider,
    store_document,
)

log = logging.getLogger(__name__)
document_bp = Blueprint("document", __name__)

DOCUMENT_CATEGORIES = {
    "Owner": {
        "7/12 | Property Card",
        "NA Order",
        "Mojani Nakasha",
        "Final Layout",
        "Land Resume Paid Receipt",
        "Aadhar Card",
        "Pan Card",
        "Cancelled Cheque",
        "8 A Document",
        "Other",
    },
    "Architect": {
        "Design Draft",
        "Final Design",
        "Sanctional Plan",
        "Sanction Order",
        "3D Design",
    },
    "Sales": {
        "Search History",
        "7/12 Property card",
        "Sanction Plan",
        "KMC Order",
        "Sale Deed",
    },
}
ALLOWED_EXTENSIONS = {
    ".pdf": "application/pdf",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
}


def _can_access_document(document, user):
    return document.company_id == user.company_id and (
        user.role == "Owner" or document.role == user.role
    )


def _document_for_user(document_id, user):
    document = Document.query.filter_by(
        id=document_id, company_id=user.company_id
    ).filter(Document.storage_key.isnot(None)).first()
    if document is None or document.project_id is None:
        return None
    if not Project.query.filter_by(
        project_id=document.project_id, company_id=user.company_id
    ).first():
        return None
    return document if _can_access_document(document, user) else None


def _detect_content_type(filename, content):
    extension = PurePosixPath(filename).suffix.lower()
    expected_type = ALLOWED_EXTENSIONS.get(extension)
    if expected_type is None:
        return None

    if content.startswith(b"%PDF-"):
        detected_type = "application/pdf"
    elif content.startswith(b"\x89PNG\r\n\x1a\n") and content[12:16] == b"IHDR":
        detected_type = "image/png"
    elif content.startswith(b"\xff\xd8\xff"):
        detected_type = "image/jpeg"
    else:
        return None
    return detected_type if detected_type == expected_type else None


def _signed_url_serializer():
    return URLSafeTimedSerializer(
        current_app.config["SECRET_KEY"], salt="document-signed-url"
    )


def _url_ttl():
    ttl = current_app.config["DOCUMENT_URL_TTL_SECONDS"]
    if not isinstance(ttl, int) or not 1 <= ttl <= 900:
        raise DocumentStorageError(
            "Document URL expiry must be between 1 and 900 seconds"
        )
    return ttl


def _download_name(filename):
    return secure_filename(filename) or "document"


def _create_signed_url(document, disposition):
    ttl = _url_ttl()
    if storage_provider() == "s3":
        return create_s3_download_url(
            document.storage_key,
            document.content_type,
            _download_name(document.original_filename),
            disposition,
        )

    file_path = local_file_path(document.storage_key)
    if not file_path.is_file():
        raise DocumentStorageError("Stored document is unavailable")
    token = _signed_url_serializer().dumps(
        {
            "document_id": document.id,
            "company_id": document.company_id,
            "storage_key": document.storage_key,
            "disposition": disposition,
        }
    )
    return url_for(
        "document.serve_local_signed_file",
        document_id=document.id,
        token=token,
    )


@document_bp.route("/documents", methods=["POST"])
@document_bp.route("/api/upload", methods=["POST"])
@roles_required("Owner", "Architect", "Sales")
def upload_document():
    user = current_user()
    role = user.role
    if user.role == "Owner":
        role = request.form.get("role", "")
    document_name = request.form.get("document", "")
    uploaded_file = request.files.get("file")
    original_filename = uploaded_file.filename if uploaded_file else ""

    if (
        role not in DOCUMENT_CATEGORIES
        or document_name not in DOCUMENT_CATEGORIES[role]
        or uploaded_file is None
        or not original_filename
        or len(original_filename) > 255
        or any(ord(character) < 32 for character in original_filename)
    ):
        return jsonify({"error": "Invalid document category or file"}), 400

    try:
        project_id = int(request.form.get("project_id", ""))
    except (TypeError, ValueError):
        return jsonify({"error": "A project is required"}), 400
    if project_id <= 0:
        return jsonify({"error": "A project is required"}), 400

    project = Project.query.filter_by(
        project_id=project_id, company_id=user.company_id
    ).first()
    if project is None:
        return jsonify({"error": "Project not found"}), 404
    if Document.query.filter_by(
        project_id=project_id, role=role, document_name=document_name
    ).filter(Document.storage_key.isnot(None)).first():
        return jsonify({"error": "A document already exists for this category"}), 409

    content = uploaded_file.read(current_app.config["DOCUMENT_MAX_SIZE_BYTES"] + 1)
    if len(content) > current_app.config["DOCUMENT_MAX_SIZE_BYTES"]:
        return jsonify({"error": "Files must be 10 MB or smaller"}), 413
    content_type = _detect_content_type(original_filename, content)
    if content_type is None:
        return jsonify({"error": "Only matching PDF, JPG, JPEG, or PNG files are allowed"}), 400

    extension = PurePosixPath(original_filename).suffix.lower()
    storage_key = (
        f"{user.company_id}/{project_id}/{uuid.uuid4().hex}{extension}"
    )
    try:
        store_document(storage_key, content, content_type)
    except DocumentStorageError:
        log.exception(
            "Could not store document for company %s and project %s",
            user.company_id,
            project_id,
        )
        return jsonify({"error": "Document storage is unavailable"}), 503

    document = Document(
        company_id=user.company_id,
        project_id=project_id,
        original_filename=original_filename,
        storage_key=storage_key,
        content_type=content_type,
        uploaded_by_id=user.id,
        role=role,
        document_name=document_name,
        metadata_json={},
    )
    try:
        db.session.add(document)
        db.session.flush()
        db.session.add(
            DocumentAudit(
                document_id=document.id,
                company_id=user.company_id,
                project_id=project_id,
                actor_id=user.id,
                action="upload",
                document_name=document_name,
                original_filename=original_filename,
            )
        )
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        try:
            delete_document(storage_key)
        except DocumentStorageError:
            log.exception("Could not remove an uncommitted document object")
        return jsonify({"error": "A document already exists for this category"}), 409
    except SQLAlchemyError:
        db.session.rollback()
        try:
            delete_document(storage_key)
        except DocumentStorageError:
            log.exception("Could not remove an uncommitted document object")
        log.exception(
            "Could not save document metadata for company %s and project %s",
            user.company_id,
            project_id,
        )
        return jsonify({"error": "Document upload could not be completed"}), 500

    return jsonify(
        {
            "id": document.id,
            "document_name": document.document_name,
            "original_filename": document.original_filename,
            "file_name": document.original_filename,
            "project_id": document.project_id,
            "role": document.role,
        }
    ), 201


@document_bp.route("/documents/<int:document_id>/signed-url", methods=["GET"])
@roles_required("Owner", "Architect", "Sales")
def get_document_signed_url(document_id):
    document = _document_for_user(document_id, current_user())
    if document is None:
        return jsonify({"error": "Document not found"}), 404
    disposition = request.args.get("disposition", "inline")
    if disposition not in {"inline", "attachment"}:
        return jsonify({"error": "Invalid document disposition"}), 400
    try:
        signed_url = _create_signed_url(document, disposition)
        ttl = _url_ttl()
    except DocumentStorageError:
        log.exception("Could not create signed URL for document %s", document_id)
        return jsonify({"error": "Document is temporarily unavailable"}), 503
    response = jsonify({"url": signed_url, "expires_in": ttl})
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@document_bp.route("/documents/<int:document_id>/file", methods=["GET"])
@roles_required("Owner", "Architect", "Sales")
def get_document_file(document_id):
    document = _document_for_user(document_id, current_user())
    if document is None:
        return jsonify({"error": "Document not found"}), 404
    try:
        signed_url = _create_signed_url(document, "inline")
    except DocumentStorageError:
        log.exception("Could not create signed URL for document %s", document_id)
        return jsonify({"error": "Document is temporarily unavailable"}), 503
    response = redirect(signed_url)
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@document_bp.route(
    "/documents/<int:document_id>/signed-content", methods=["GET"]
)
def serve_local_signed_file(document_id):
    token = request.args.get("token", "")
    try:
        payload = _signed_url_serializer().loads(token, max_age=_url_ttl())
    except (BadSignature, DocumentStorageError):
        return jsonify({"error": "Signed document URL is invalid or expired"}), 403

    try:
        provider = storage_provider()
    except DocumentStorageError:
        log.exception("Could not access local document storage")
        return jsonify({"error": "Document is temporarily unavailable"}), 503
    if (
        provider != "local"
        or not isinstance(payload, dict)
        or payload.get("document_id") != document_id
        or payload.get("disposition") not in {"inline", "attachment"}
    ):
        return jsonify({"error": "Signed document URL is invalid or expired"}), 403

    document = Document.query.filter_by(
        id=document_id,
        company_id=payload.get("company_id"),
        storage_key=payload.get("storage_key"),
    ).first()
    if document is None or document.project_id is None:
        return jsonify({"error": "Document not found"}), 404
    if not Project.query.filter_by(
        project_id=document.project_id, company_id=document.company_id
    ).first():
        return jsonify({"error": "Document not found"}), 404
    try:
        file_path = local_file_path(document.storage_key)
    except DocumentStorageError:
        log.error("Invalid storage key for document %s", document_id)
        return jsonify({"error": "Document file is unavailable"}), 500
    if not file_path.is_file():
        return jsonify({"error": "Document file is unavailable"}), 404

    response = send_file(
        file_path,
        mimetype=document.content_type,
        as_attachment=payload["disposition"] == "attachment",
        download_name=_download_name(document.original_filename),
        conditional=True,
    )
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@document_bp.route("/api/documents", methods=["GET"])
@document_bp.route("/documents", methods=["GET"])
@roles_required("Owner", "Architect", "Sales")
def get_documents():
    user = current_user()
    query = (
        Document.query.join(Project, Project.project_id == Document.project_id)
        .filter(
            Document.company_id == user.company_id,
            Project.company_id == user.company_id,
            Document.storage_key.isnot(None),
        )
    )
    project_id = request.args.get("project_id", type=int)
    if project_id is not None:
        if not Project.query.filter_by(
            project_id=project_id, company_id=user.company_id
        ).first():
            return jsonify({"error": "Project not found"}), 404
        query = query.filter(Document.project_id == project_id)
    if user.role != "Owner":
        query = query.filter(Document.role == user.role)
    documents = query.order_by(Document.id).all()
    return jsonify(
        [
            {
                "id": document.id,
                "project_id": document.project_id,
                "document_name": document.document_name,
                "original_filename": document.original_filename,
                "file_name": document.original_filename,
                "role": document.role,
            }
            for document in documents
        ]
    )


@document_bp.route("/api/delete/<int:document_id>", methods=["DELETE"])
@document_bp.route("/documents/<int:document_id>", methods=["DELETE"])
@roles_required("Owner", "Architect", "Sales")
def delete_document_route(document_id):
    user = current_user()
    document = _document_for_user(document_id, user)
    if document is None:
        return jsonify({"error": "Document not found"}), 404

    storage_key = document.storage_key
    audit = DocumentAudit(
        document_id=document.id,
        company_id=user.company_id,
        project_id=document.project_id,
        actor_id=user.id,
        action="delete",
        document_name=document.document_name,
        original_filename=document.original_filename,
    )
    try:
        db.session.add(audit)
        db.session.flush()
        db.session.delete(document)
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        log.exception("Could not delete document record %s", document_id)
        return jsonify({"error": "Document deletion could not be completed"}), 500

    try:
        delete_document(storage_key)
    except DocumentStorageError:
        log.exception("Could not clean up stored object for document %s", document_id)
        return jsonify(
            {"error": "Document record deleted but stored file cleanup failed"}
        ), 500
    return "", 204
