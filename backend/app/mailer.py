import smtplib
import ssl
from email.message import EmailMessage

from flask import current_app


def send_password_reset_email(recipient, reset_url):
    message = EmailMessage()
    message["Subject"] = "Reset your construction management password"
    message["From"] = current_app.config["SMTP_FROM_EMAIL"]
    message["To"] = recipient
    message.set_content(
        "A password reset was requested for your account.\n\n"
        f"Use this link within 30 minutes to choose a new password:\n{reset_url}\n\n"
        "If you did not request this change, you can ignore this email."
    )

    with smtplib.SMTP(
        current_app.config["SMTP_HOST"],
        current_app.config["SMTP_PORT"],
        timeout=10,
    ) as server:
        if current_app.config["SMTP_USE_TLS"]:
            server.starttls(context=ssl.create_default_context())
        username = current_app.config["SMTP_USERNAME"]
        password = current_app.config["SMTP_PASSWORD"]
        if username and password:
            server.login(username, password)
        elif username or password:
            raise smtplib.SMTPException(
                "SMTP username and password must be configured together"
            )
        refused = server.send_message(message)
        if recipient in refused:
            raise smtplib.SMTPRecipientsRefused(refused)
