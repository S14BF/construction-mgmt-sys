from datetime import datetime

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class Company(db.Model):
    __tablename__ = "companies"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255), nullable=False)
    logo_url = db.Column(db.String(2048))
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    users = db.relationship("User", back_populates="company", cascade="all, delete-orphan")
    task_templates = db.relationship(
        "TaskTemplate", back_populates="company", cascade="all, delete-orphan"
    )


class User(db.Model):
    __tablename__ = "users"
    __table_args__ = (
        db.CheckConstraint(
            "role IN ('Owner', 'Architect', 'Sales')", name="ck_users_role"
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "companies.id", ondelete="CASCADE", name="fk_users_company_id"
        ),
        nullable=False,
        index=True,
    )
    full_name = db.Column(db.String(255), nullable=False)
    email = db.Column(db.String(254), nullable=False, unique=True, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    token_version = db.Column(db.Integer, nullable=False, default=0)
    password_reset_hash = db.Column(db.String(64))
    password_reset_expires_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    company = db.relationship("Company", back_populates="users")
    auth_sessions = db.relationship(
        "AuthSession", back_populates="user", cascade="all, delete-orphan"
    )


class Invite(db.Model):
    __tablename__ = "invites"
    __table_args__ = (
        db.CheckConstraint(
            "role IN ('Architect', 'Sales')", name="ck_invites_role"
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "companies.id", ondelete="CASCADE", name="fk_invites_company_id"
        ),
        nullable=False,
        index=True,
    )
    email = db.Column(db.String(254), nullable=False)
    role = db.Column(db.String(20), nullable=False)
    token_hash = db.Column(db.String(64), nullable=False, unique=True)
    expires_at = db.Column(db.DateTime, nullable=False)
    used_at = db.Column(db.DateTime)
    invited_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE", name="fk_invites_invited_by_id"),
        nullable=False,
    )
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    company = db.relationship("Company")
    invited_by = db.relationship("User", foreign_keys=[invited_by_id])


class AuthSession(db.Model):
    __tablename__ = "auth_sessions"

    id = db.Column(db.String(32), primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE", name="fk_auth_sessions_user_id"),
        nullable=False,
        index=True,
    )
    refresh_jti = db.Column(db.String(36), nullable=False, unique=True)
    expires_at = db.Column(db.DateTime, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    user = db.relationship("User", back_populates="auth_sessions")


class Project(db.Model):
    __tablename__ = "projects"
    __table_args__ = (
        db.UniqueConstraint(
            "project_id", "company_id", name="uq_projects_project_company"
        ),
    )

    project_id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "companies.id", ondelete="CASCADE", name="fk_projects_company_id"
        ),
        nullable=True,
        index=True,
    )
    project_name = db.Column(db.String(255), nullable=False)
    location = db.Column(db.String(255), nullable=False)
    project_type = db.Column(db.String(100), nullable=False)
    sponsor = db.Column(db.String(255), nullable=False)
    budget = db.Column(db.Float, nullable=False)
    project_area = db.Column(db.Float, nullable=False)
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)

    tasks = db.relationship(
        "Task", back_populates="project", cascade="all, delete-orphan"
    )


class Task(db.Model):
    __tablename__ = "tasks"

    task_id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "companies.id", ondelete="CASCADE", name="fk_tasks_company_id"
        ),
        nullable=True,
        index=True,
    )
    project_id = db.Column(
        db.Integer, db.ForeignKey("projects.project_id", ondelete="CASCADE"),
        nullable=False,
    )
    task_name = db.Column(db.String(255), nullable=False)
    phase = db.Column(db.String(255), nullable=False)
    completed = db.Column(db.Boolean, nullable=False, default=False)

    project = db.relationship("Project", back_populates="tasks")


class TaskTemplate(db.Model):
    __tablename__ = "task_templates"

    task_template_id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "companies.id",
            ondelete="CASCADE",
            name="fk_task_templates_company_id",
        ),
        nullable=True,
        index=True,
    )
    task_name = db.Column(db.String(255), nullable=False)
    phase = db.Column(db.String(255), nullable=False)

    company = db.relationship("Company", back_populates="task_templates")


class Document(db.Model):
    __tablename__ = "documents"
    __table_args__ = (
        db.ForeignKeyConstraint(
            ["project_id", "company_id"],
            ["projects.project_id", "projects.company_id"],
            ondelete="RESTRICT",
            name="fk_documents_project_company",
        ),
        db.CheckConstraint(
            "project_id IS NULL OR company_id IS NOT NULL",
            name="ck_documents_project_company",
        ),
        db.UniqueConstraint(
            "project_id", "role", "document_name",
            name="uq_documents_project_role_category",
        ),
        db.UniqueConstraint("storage_key", name="uq_documents_storage_key"),
    )

    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "companies.id", ondelete="CASCADE", name="fk_documents_company_id"
        ),
        nullable=True,
        index=True,
    )
    project_id = db.Column(
        db.Integer,
        nullable=True,
        index=True,
    )
    original_filename = db.Column(db.String(255))
    storage_key = db.Column(db.String(512))
    content_type = db.Column(db.String(100))
    uploaded_by_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "users.id",
            ondelete="SET NULL",
            name="fk_documents_uploaded_by_id",
        ),
        nullable=True,
        index=True,
    )
    role = db.Column(db.String(50), nullable=False)
    document_name = db.Column(db.String(255), nullable=False)
    metadata_json = db.Column("metadata", db.JSON, nullable=False)

    project = db.relationship("Project")


class DocumentAudit(db.Model):
    __tablename__ = "document_audits"
    __table_args__ = (
        db.CheckConstraint(
            "action IN ('upload', 'delete')", name="ck_document_audits_action"
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    document_id = db.Column(
        db.Integer,
        db.ForeignKey("documents.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    company_id = db.Column(
        db.Integer,
        db.ForeignKey("companies.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    project_id = db.Column(
        db.Integer,
        db.ForeignKey("projects.project_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    actor_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    action = db.Column(db.String(20), nullable=False)
    document_name = db.Column(db.String(255), nullable=False)
    original_filename = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class Meeting(db.Model):
    __tablename__ = "meeting"

    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "companies.id", ondelete="CASCADE", name="fk_meeting_company_id"
        ),
        nullable=True,
        index=True,
    )
    meeting_topic = db.Column(db.String(255), nullable=False)
    place = db.Column(db.String(255), nullable=False)
    location = db.Column(db.String(255), nullable=False)
    date_time = db.Column(db.DateTime, nullable=False)
    client_name = db.Column(db.String(255), nullable=False)
    status = db.Column(db.String(50), nullable=False, default="Scheduled")
    agenda = db.Column(db.Text, nullable=False)
    notes = db.Column(db.Text)

    notifications = db.relationship(
        "Notification", back_populates="meeting", cascade="all, delete-orphan"
    )


class Notification(db.Model):
    __tablename__ = "notification"

    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "companies.id", ondelete="CASCADE", name="fk_notification_company_id"
        ),
        nullable=True,
        index=True,
    )
    meeting_id = db.Column(
        db.Integer, db.ForeignKey("meeting.id", ondelete="CASCADE"), nullable=False
    )
    notification_type = db.Column(db.String(50), nullable=False)
    recipient = db.Column(db.String(255), nullable=False)
    message = db.Column(db.Text, nullable=False)
    sent_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    status = db.Column(db.String(50), nullable=False, default="Sent")
    is_read = db.Column("read", db.Boolean, nullable=False, default=False)

    meeting = db.relationship("Meeting", back_populates="notifications")
