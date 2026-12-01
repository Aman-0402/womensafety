"""Password reset email over SMTP, sent in the background."""
import logging
import smtplib
import ssl
import threading
from email.message import EmailMessage

log = logging.getLogger(__name__)


def mail_configured(config):
    return bool(config["SMTP_HOST"] and config["MAIL_FROM"])


def _deliver(settings, message):
    try:
        with smtplib.SMTP(settings["SMTP_HOST"], settings["SMTP_PORT"], timeout=10) as smtp:
            smtp.starttls(context=ssl.create_default_context())
            if settings["SMTP_USER"]:
                smtp.login(settings["SMTP_USER"], settings["SMTP_PASSWORD"])
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException) as error:
        log.error("Password reset email failed: %s", type(error).__name__)


def send_reset_email(config, recipient, link):
    message = EmailMessage()
    message["Subject"] = "Reset your Women Safety password"
    message["From"] = config["MAIL_FROM"]
    message["To"] = recipient
    message.set_content(
        "Use this link to choose a new password. It works once and expires in 30 minutes.\n\n"
        f"{link}\n\nIf you didn't ask for this, ignore this email."
    )
    # A background thread keeps the response time the same for known and unknown emails.
    threading.Thread(target=_deliver, args=(dict(config), message), daemon=True).start()
