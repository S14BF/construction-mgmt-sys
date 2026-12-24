import logging
import math
from datetime import datetime

from flask import Blueprint, jsonify, request
from sqlalchemy.exc import SQLAlchemyError

from ..models import Document, Project, Task, TaskTemplate, db
from ..security import current_user, roles_required

log = logging.getLogger(__name__)
project_bp = Blueprint("project", __name__)

PROJECT_FIELDS = (
    "project_name",
    "location",
    "project_type",
    "sponsor",
    "budget",
    "project_area",
    "start_date",
    "end_date",
)


def _project_json(project):
    return {
        "project_id": project.project_id,
        "project_name": project.project_name,
        "location": project.location,
        "project_type": project.project_type,
        "sponsor": project.sponsor,
        "budget": project.budget,
        "project_area": project.project_area,
        "start_date": project.start_date.isoformat(),
        "end_date": project.end_date.isoformat(),
    }


def _parse_date(value):
    if not isinstance(value, str):
        raise ValueError("Dates must use YYYY-MM-DD format")
    return datetime.strptime(value, "%Y-%m-%d").date()


def _project_values(data):
    if not isinstance(data, dict):
        raise ValueError("Request body must be a JSON object")
    missing = [field for field in PROJECT_FIELDS if field not in data]
    if missing:
        raise ValueError(f"Missing required fields: {', '.join(missing)}")

    values = {field: data[field] for field in PROJECT_FIELDS}
    for field in ("project_name", "location", "project_type", "sponsor"):
        if not isinstance(values[field], str) or not values[field].strip():
            raise ValueError(f"{field} is required")
        values[field] = values[field].strip()

    for field in ("budget", "project_area"):
        if isinstance(values[field], bool):
            raise ValueError(f"{field} must be a number")
        try:
            values[field] = float(values[field])
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{field} must be a number") from exc
        if not math.isfinite(values[field]) or values[field] <= 0:
            raise ValueError(f"{field} must be a finite number greater than zero")

    values["start_date"] = _parse_date(values["start_date"])
    values["end_date"] = _parse_date(values["end_date"])
    if values["end_date"] < values["start_date"]:
        raise ValueError("End date must be on or after start date")
    return values


def _task_template_values(data):
    if not isinstance(data, dict):
        raise ValueError("Request body must be a JSON object")
    values = {}
    for field in ("task_name", "phase"):
        value = data.get(field)
        if not isinstance(value, str) or not value.strip() or len(value.strip()) > 255:
            raise ValueError(f"{field.replace('_', ' ').capitalize()} is required")
        values[field] = value.strip()
    return values


def _task_template_json(template):
    return {
        "task_template_id": template.task_template_id,
        "task_name": template.task_name,
        "phase": template.phase,
    }


@project_bp.route("/task-templates", methods=["GET"])
@roles_required("Owner")
def get_task_templates():
    templates = (
        TaskTemplate.query.filter_by(company_id=current_user().company_id)
        .order_by(TaskTemplate.task_template_id)
        .all()
    )
    return jsonify([_task_template_json(template) for template in templates])


@project_bp.route("/task-templates", methods=["POST"])
@roles_required("Owner")
def add_task_template():
    try:
        values = _task_template_values(request.get_json(silent=True))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    template = TaskTemplate(**values, company_id=current_user().company_id)
    db.session.add(template)
    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        log.exception("Could not add a task template")
        return jsonify({"error": "Could not add task template"}), 500
    return jsonify(_task_template_json(template)), 201


@project_bp.route("/task-templates/<int:template_id>", methods=["PUT"])
@roles_required("Owner")
def update_task_template(template_id):
    template = TaskTemplate.query.filter_by(
        task_template_id=template_id, company_id=current_user().company_id
    ).first()
    if template is None:
        return jsonify({"error": "Task template not found"}), 404
    try:
        values = _task_template_values(request.get_json(silent=True))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    template.task_name = values["task_name"]
    template.phase = values["phase"]
    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        log.exception("Could not update task template %s", template_id)
        return jsonify({"error": "Could not update task template"}), 500
    return jsonify(_task_template_json(template))


@project_bp.route("/task-templates/<int:template_id>", methods=["DELETE"])
@roles_required("Owner")
def delete_task_template(template_id):
    template = TaskTemplate.query.filter_by(
        task_template_id=template_id, company_id=current_user().company_id
    ).first()
    if template is None:
        return jsonify({"error": "Task template not found"}), 404
    db.session.delete(template)
    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        log.exception("Could not delete task template %s", template_id)
        return jsonify({"error": "Could not delete task template"}), 500
    return "", 204


@project_bp.route("/projects_list", methods=["GET"])
@roles_required("Owner", "Architect", "Sales")
def projects_list():
    projects = (
        Project.query.filter_by(company_id=current_user().company_id)
        .order_by(Project.project_id)
        .all()
    )
    return jsonify(
        [
            {
                "project_id": project.project_id,
                "project_name": project.project_name.title(),
                "location": project.location.capitalize(),
                "start_date": project.start_date.isoformat(),
                "end_date": project.end_date.isoformat(),
            }
            for project in projects
        ]
    )


@project_bp.route("/project_details", methods=["GET"])
@roles_required("Owner", "Architect", "Sales")
def get_project_details():
    project_id = request.args.get("project", type=int)
    if project_id is None:
        return jsonify({"message": "Project ID is required"}), 400

    project = Project.query.filter_by(
        project_id=project_id, company_id=current_user().company_id
    ).first()
    if not project:
        return jsonify({"message": "Project not found"}), 404
    return jsonify(_project_json(project))


@project_bp.route("/update_project/<int:project_id>", methods=["PUT"])
@roles_required("Owner")
def update_project(project_id):
    project = Project.query.filter_by(
        project_id=project_id, company_id=current_user().company_id
    ).first()
    if not project:
        return jsonify({"message": "Project not found"}), 404

    try:
        values = _project_values(request.get_json(silent=True))
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 400

    for field, value in values.items():
        setattr(project, field, value)
    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        log.exception("Error updating project %s", project_id)
        return jsonify({"message": "Error updating project"}), 500
    return jsonify(
        {"message": "Project updated successfully!", "project": _project_json(project)}
    )


@project_bp.route("/schedule/add_project", methods=["POST"])
@roles_required("Owner")
def add_project():
    try:
        company_id = current_user().company_id
        project = Project(
            **_project_values(request.get_json(silent=True)),
            company_id=company_id,
        )
        project.tasks = [
            Task(
                task_name=template.task_name,
                phase=template.phase,
                company_id=company_id,
            )
            for template in TaskTemplate.query.filter_by(
                company_id=company_id
            ).order_by(TaskTemplate.task_template_id).all()
        ]
        db.session.add(project)
        db.session.commit()
    except ValueError as exc:
        db.session.rollback()
        return jsonify({"message": str(exc)}), 400
    except SQLAlchemyError:
        db.session.rollback()
        log.exception("Error adding project and tasks")
        return jsonify({"message": "Error adding project and tasks"}), 500

    return jsonify(
        {
            "message": "Project and tasks added successfully!",
            "project_id": project.project_id,
        }
    ), 201


@project_bp.route("/delete_task/<int:task_id>", methods=["DELETE"])
@roles_required("Owner")
def delete_task(task_id):
    task = Task.query.filter_by(
        task_id=task_id, company_id=current_user().company_id
    ).first()
    if not task:
        return jsonify({"message": "Task not found"}), 404
    db.session.delete(task)
    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        log.exception("Error deleting task %s", task_id)
        return jsonify({"message": "Error deleting task"}), 500
    return jsonify({"message": "Task deleted successfully!"})


@project_bp.route("/tasks/<int:project_id>", methods=["GET"])
@roles_required("Owner")
def get_project_tasks(project_id):
    project = Project.query.filter_by(
        project_id=project_id, company_id=current_user().company_id
    ).first()
    if project is None:
        return jsonify({"message": "Project not found"}), 404
    tasks = (
        Task.query.filter_by(
            project_id=project_id, company_id=current_user().company_id
        )
        .order_by(Task.task_id)
        .all()
    )
    return jsonify(
        [
            {
                "task_id": task.task_id,
                "project_id": task.project_id,
                "task_name": task.task_name,
                "phase": task.phase,
                "completed": task.completed,
            }
            for task in tasks
        ]
    )


@project_bp.route("/delete_project/<int:project_id>", methods=["DELETE"])
@roles_required("Owner")
def delete_project(project_id):
    project = Project.query.filter_by(
        project_id=project_id, company_id=current_user().company_id
    ).first()
    if not project:
        return jsonify({"message": "Project not found"}), 404
    if Document.query.filter_by(
        project_id=project_id, company_id=current_user().company_id
    ).first():
        return jsonify({"message": "Delete the project's documents first"}), 409
    db.session.delete(project)
    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        log.exception("Error deleting project %s", project_id)
        return jsonify({"message": "Error deleting project"}), 500
    return jsonify({"message": "Project deleted successfully!"})


@project_bp.route("/project_status/<int:project_id>", methods=["GET"])
@roles_required("Owner")
def get_project_status(project_id):
    project = Project.query.filter_by(
        project_id=project_id, company_id=current_user().company_id
    ).first()
    if project is None:
        return jsonify({"message": "Project not found"}), 404
    tasks = (
        Task.query.filter_by(
            project_id=project_id, company_id=current_user().company_id
        )
        .order_by(Task.task_id)
        .all()
    )
    completed_tasks = sum(task.completed for task in tasks)
    total_tasks = len(tasks)
    percentage = round(completed_tasks / total_tasks * 100, 2) if total_tasks else 0.0
    return jsonify(
        {
            "tasks": [
                {
                    "task_id": task.task_id,
                    "task_name": task.task_name,
                    "phase": task.phase,
                    "completed": task.completed,
                }
                for task in tasks
            ],
            "completion_percentage": percentage,
            "completed_tasks": completed_tasks,
            "total_tasks": total_tasks,
        }
    )


@project_bp.route("/update_task/<int:task_id>", methods=["PUT"])
@roles_required("Owner")
def update_task_status(task_id):
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not isinstance(data.get("completed"), bool):
        return jsonify({"message": "Completion status must be a boolean"}), 400

    task = Task.query.filter_by(
        task_id=task_id, company_id=current_user().company_id
    ).first()
    if not task:
        return jsonify({"message": "Task not found"}), 404
    task.completed = data["completed"]
    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        log.exception("Error updating task %s", task_id)
        return jsonify({"message": "Error updating task status"}), 500
    return jsonify({"message": "Task status updated successfully!"})


@project_bp.route("/add_task", methods=["POST"])
@roles_required("Owner")
def add_task():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"message": "Request body must be a JSON object"}), 400
    project_id = data.get("project_id")
    task_name = data.get("task_name")
    phase = data.get("phase")
    if (
        not isinstance(project_id, int)
        or isinstance(project_id, bool)
        or not isinstance(task_name, str)
        or not task_name.strip()
        or not isinstance(phase, str)
        or not phase.strip()
    ):
        return jsonify({"message": "Project ID, task name, and phase are required"}), 400
    if not isinstance(data.get("completed", False), bool):
        return jsonify({"message": "Completion status must be a boolean"}), 400
    company_id = current_user().company_id
    if not Project.query.filter_by(
        project_id=project_id, company_id=company_id
    ).first():
        return jsonify({"message": "Project not found"}), 404

    task = Task(
        project_id=project_id,
        company_id=company_id,
        task_name=task_name.strip(),
        phase=phase.strip(),
        completed=data.get("completed", False),
    )
    db.session.add(task)
    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        log.exception("Error adding task to project %s", project_id)
        return jsonify({"message": "Error adding task"}), 500
    return jsonify({"message": "Task added successfully!", "task_id": task.task_id}), 201
