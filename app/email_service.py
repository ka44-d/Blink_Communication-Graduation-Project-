
import smtplib

import logging

logger = logging.getLogger(__name__)
from email.message import EmailMessage

from app.database import settings


def send_verification_email(to_email: str, code: str):
    message = EmailMessage()

    message["Subject"] = "Blink Communication - Email Verification"
    message["From"] = settings.EMAIL_ADDRESS
    message["To"] = to_email

    message.set_content(
        f"""
Hello,

Welcome to Blink Communication!

Your email verification code is: {code}

This code expires in 10 minutes.

If you did not create an account, please ignore this email.

Blink Communication Team
"""
    )

    try:
        with smtplib.SMTP(
            settings.SMTP_HOST,
            settings.SMTP_PORT,
            timeout=20
        ) as server:
            server.starttls()
            server.login(
                settings.EMAIL_ADDRESS,
                settings.EMAIL_APP_PASSWORD
            )
            server.send_message(message)

        logger.info("Verification email sent successfully to %s", to_email)

    except Exception:
        logger.exception("Failed to send verification email to %s", to_email)
        raise



def send_password_reset_email(to_email: str, code: str):
    message = EmailMessage()

    message["Subject"] = "Blink Communication - Password Reset"
    message["From"] = settings.EMAIL_ADDRESS
    message["To"] = to_email

    message.set_content(f"""
Hello,

We received a request to reset your Blink Communication password.

Your password reset code is:

{code}

This code expires in 10 minutes.

If you did not request a password reset, please ignore this email.

Best regards,
Blink Communication Team
""")

    try:
        with smtplib.SMTP(
            settings.SMTP_HOST,
            settings.SMTP_PORT,
            timeout=20
        ) as server:
            server.starttls()
            server.login(
                settings.EMAIL_ADDRESS,
                settings.EMAIL_APP_PASSWORD
            )
            server.send_message(message)

        logger.info("Password reset email sent successfully to %s", to_email)

    except Exception:
        logger.exception("Failed to send password reset email to %s", to_email)
        raise