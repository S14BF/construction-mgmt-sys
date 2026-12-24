import logging
from datetime import datetime

from flask import Blueprint, jsonify, request
from sqlalchemy.exc import SQLAlchemyError

from ..models import Meeting, Notification, db
from ..security import current_user, roles_required

log = logging.getLogger(__name__)
meeting_bp = Blueprint("meeting_bp", __name__)
MEETING_FIELDS = (
    "meeting_topic",
    "place",
    "location",
    "date_time",
    "client_name",
    "agenda",
)


def _meeting_values(data):
    if not isinstance(data, dict):
        raise ValueError("Request body must be a JSON object")
    missing = [field for field in MEETING_FIELDS if field not in data]
    if missing:
        raise ValueError(f"Missing required fields: {', '.join(missing)}")

    values = {}
    for field in ("meeting_topic", "place", "location", "client_name", "agenda"):
        value = data[field]
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{field} is required")
        values[field] = value.strip()
    try:
        values["date_time"] = datetime.fromisoformat(data["date_time"])
    except (TypeError, ValueError) as exc:
        raise ValueError("Invalid date format. Please use YYYY-MM-DDTHH:MM") from exc

    status = data.get("status", "Scheduled")
    if status not in ("Scheduled", "Completed"):
        raise ValueError("Status must be Scheduled or Completed")
    values["status"] = status
    notes = data.get("notes", "")
    if not isinstance(notes, str):
        raise ValueError("notes must be a string")
    values["notes"] = notes
    return values


def _meeting_json(meeting):
    return {
        "id": meeting.id,
        "meeting_topic": meeting.meeting_topic,
        "place": meeting.place,
        "location": meeting.location,
        "date_time": meeting.date_time.isoformat(),
        "client_name": meeting.client_name,
        "status": meeting.status,
        "agenda": meeting.agenda,
        "notes": meeting.notes or "",
    }


@meeting_bp.route("/meetings", methods=["POST"])
@roles_required("Owner")
def create_meeting():
    try:
        company_id = current_user().company_id
        meeting = Meeting(
            **_meeting_values(request.get_json(silent=True)),
            company_id=company_id,
        )
        db.session.add(meeting)
        db.session.flush()
        db.session.add(
            Notification(
                meeting_id=meeting.id,
                company_id=company_id,
                notification_type="Reminder",
                recipient=meeting.client_name,
                message=(
                    f"Reminder: {meeting.meeting_topic} is scheduled at "
                    f"{meeting.place}."
                ),
            )
        )
        db.session.commit()
    except ValueError as exc:
        db.session.rollback()
        return jsonify({"error": str(exc)}), 400
    except SQLAlchemyError:
        db.session.rollback()
        log.exception("Error creating meeting and notification")
        return jsonify({"error": "Could not schedule meeting"}), 500

    return jsonify({"message": "Meeting Scheduled & Notification Created"}), 201


@meeting_bp.route("/meetings", methods=["GET"])
@roles_required("Owner", "Architect", "Sales")
def get_meetings():
    meetings = (
        Meeting.query.filter_by(company_id=current_user().company_id)
        .order_by(Meeting.date_time)
        .all()
    )
    return jsonify([_meeting_json(meeting) for meeting in meetings])


@meeting_bp.route("/notifications", methods=["GET"])
@roles_required("Owner")
def get_notifications():
    notifications = (
        db.session.query(Notification, Meeting.date_time)
        .join(Meeting)
        .filter(Notification.company_id == current_user().company_id)
        .order_by(Notification.sent_at.desc())
        .all()
    )
    return jsonify(
        [
            {
                "id": notification.id,
                "notification_type": notification.notification_type,
                "recipient": notification.recipient,
                "message": notification.message,
                "sent_at": notification.sent_at.strftime("%Y-%m-%d %H:%M"),
                "status": notification.status,
                "read": notification.is_read,
                "meeting_date": meeting_date.strftime("%Y-%m-%d"),
                "meeting_time": meeting_date.strftime("%H:%M"),
            }
            for notification, meeting_date in notifications
        ]
    )


@meeting_bp.route("/notifications/mark-read", methods=["POST"])
@roles_required("Owner")
def mark_notifications_read():
    try:
        marked_count = (
            Notification.query.filter_by(
                company_id=current_user().company_id, is_read=False
            )
            .update({"is_read": True}, synchronize_session=False)
        )
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        log.exception("Error marking notifications as read")
        return jsonify({"error": "Could not mark notifications as read"}), 500
    return jsonify({"marked_read": marked_count})


@meeting_bp.route("/meetings/<int:meeting_id>", methods=["PUT"])
@roles_required("Owner")
def update_meeting(meeting_id):
    meeting = Meeting.query.filter_by(
        id=meeting_id, company_id=current_user().company_id
    ).first()
    if not meeting:
        return jsonify({"error": "Meeting not found"}), 404
    try:
        values = _meeting_values(request.get_json(silent=True))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    for field, value in values.items():
        setattr(meeting, field, value)
    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        log.exception("Error updating meeting %s", meeting_id)
        return jsonify({"error": "Could not update meeting"}), 500
    return jsonify({"message": "Meeting updated successfully"})


@meeting_bp.route("/meetings/<int:meeting_id>", methods=["DELETE"])
@roles_required("Owner")
def delete_meeting(meeting_id):
    meeting = Meeting.query.filter_by(
        id=meeting_id, company_id=current_user().company_id
    ).first()
    if not meeting:
        return jsonify({"error": "Meeting not found"}), 404
    db.session.delete(meeting)
    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        log.exception("Error deleting meeting %s", meeting_id)
        return jsonify({"error": "Could not delete meeting"}), 500
    return jsonify({"message": "Meeting deleted successfully"})
