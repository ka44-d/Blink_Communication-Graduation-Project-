
import logging
from datetime import datetime, timedelta, timezone

from app.database import SessionLocal
from app.models import EmailOutbox
from app.email_encryption import decrypt_email_code
from app.email_service import (
    send_verification_email,
    send_password_reset_email,
)

logger = logging.getLogger(__name__)

MAX_EMAIL_ATTEMPTS = 5
EMAIL_BATCH_SIZE = 20
EMAIL_PROCESSING_TIMEOUT_MINUTES = 5


def process_pending_emails():
    db = SessionLocal()

    try:
        for _ in range(EMAIL_BATCH_SIZE):
            now = datetime.now(timezone.utc)

            stale_before = now - timedelta(
                minutes=EMAIL_PROCESSING_TIMEOUT_MINUTES
            )

            # Claim one pending email.
            email = (
                db.query(EmailOutbox)
                .filter(
                    EmailOutbox.sent_at.is_(None),
                    EmailOutbox.attempts < MAX_EMAIL_ATTEMPTS,
                    EmailOutbox.next_retry_at <= now,
                    (
                        EmailOutbox.processing_started_at.is_(None)
                        | (
                            EmailOutbox.processing_started_at
                            <= stale_before
                        )
                    ),
                )
                .order_by(EmailOutbox.id.asc())
                .with_for_update(skip_locked=True)
                .first()
            )

            if email is None:
                break

            email_id = email.id
            recipient = email.recipient
            encrypted_code = email.encrypted_code
            email_type = email.email_type

            # Mark email as processing and release the database lock.
            email.processing_started_at = now
            db.commit()

            try:
                # Decrypt the email code.
                code = decrypt_email_code(encrypted_code)

                # Send the appropriate email.
                if email_type == "verification":
                    send_verification_email(recipient, code)

                elif email_type == "password_reset":
                    send_password_reset_email(recipient, code)

                else:
                    raise ValueError(
                        f"Unsupported email type: {email_type}"
                    )

                # Mark the email as successfully sent.
                email = db.query(EmailOutbox).filter(
                    EmailOutbox.id == email_id
                ).first()

                if email:
                    email.sent_at = datetime.now(timezone.utc)
                    email.processing_started_at = None
                    db.commit()

                logger.info(
                    "Email sent successfully. Outbox ID: %s",
                    email_id,
                )

            except Exception:
                db.rollback()

                # Retrieve the email record again.
                email = db.query(EmailOutbox).filter(
                    EmailOutbox.id == email_id
                ).first()

                if email:
                    email.attempts += 1
                    email.processing_started_at = None

                    # Stop automatic retries after the maximum attempts.
                    if email.attempts >= MAX_EMAIL_ATTEMPTS:
                        db.commit()

                        logger.error(
                            "Email reached maximum retry attempts. "
                            "Manual intervention required. Outbox ID: %s",
                            email_id,
                        )

                    else:
                        # Exponential retry delay.
                        delay_minutes = min(
                            2 ** email.attempts,
                            60
                        )

                        email.next_retry_at = (
                            datetime.now(timezone.utc)
                            + timedelta(minutes=delay_minutes)
                        )

                        db.commit()

                        logger.exception(
                            "Email sending failed. Outbox ID: %s. "
                            "Attempt: %s. Retry in %s minutes.",
                            email_id,
                            email.attempts,
                            delay_minutes,
                        )

    except Exception:
        db.rollback()
        logger.exception("Failed to process pending emails")
        raise

    finally:
        db.close()
