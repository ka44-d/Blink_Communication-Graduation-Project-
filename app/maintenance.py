import logging
from datetime import datetime, timezone

from app.database import SessionLocal
from app.models import RevokedToken

logger = logging.getLogger(__name__)


def cleanup_expired_revoked_tokens():
    db = SessionLocal()

    try:
        now = datetime.now(timezone.utc)

        deleted_count = db.query(RevokedToken).filter(
            RevokedToken.expires_at <= now
        ).delete(synchronize_session=False)

        db.commit()

        logger.info(
            "Expired revoked tokens cleanup completed. "
            "Deleted: %s",
            deleted_count
        )

        return deleted_count

    except Exception:
        db.rollback()
        logger.exception(
            "Failed to clean up expired revoked tokens"
        )
        raise

    finally:
        db.close()