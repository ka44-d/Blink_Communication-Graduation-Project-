
import jwt
from fastapi import Request
from app.rate_limiter import limiter
from app.database import settings
from app.models import RevokedToken
from app.dependencies import get_current_user
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from datetime import datetime, timedelta, timezone
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
    BackgroundTasks
)
from sqlalchemy.orm import Session
from app.email_encryption import encrypt_email_code
from app.email_outbox_service import process_pending_emails
from app.database import get_db

from app.schemas import (
    UserRegister,
    UserResponse,
    EmailVerificationRequest,
    ResendVerificationRequest,
    UserLogin,
    PasswordResetRequest,
    PasswordResetConfirm,
    RefreshTokenRequest
)

from app.security import (
    hash_password,
    generate_verification_code,
    hash_verification_code,
    verify_password,
    create_access_token,
    generate_refresh_token,
    hash_refresh_token,
    generate_token_family_id
)
from app.models import (
    User,
    EmailVerificationCode,
    EmailOutbox,
    PasswordResetCode,
    RefreshToken
)


from sqlalchemy.dialects.postgresql import insert

router = APIRouter(prefix="/auth", tags=["Authentication"])
bearer_scheme = HTTPBearer()




@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED
)
@limiter.limit("3/hour")
def register_user(
    request: Request,
    user_data: UserRegister,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    existing_username = db.query(User).filter(
        User.username == user_data.username
    ).first()

    if existing_username:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username already exists"
        )

    existing_email = db.query(User).filter(
        User.email == str(user_data.email)
    ).first()

    if existing_email:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already exists"
        )

    try:
        now = datetime.now(timezone.utc)

        # Create new user
        new_user = User(
            username=user_data.username,
            email=str(user_data.email),
            password_hash=hash_password(user_data.password)
        )

        db.add(new_user)
        db.flush()

        # Generate verification code
        code = generate_verification_code()

        verification_record = EmailVerificationCode(
            user_id=new_user.id,
            code_hash=hash_verification_code(code),
            expires_at=now + timedelta(minutes=10),
            created_at=now
        )

        db.add(verification_record)

        # Save encrypted email in the outbox
        outbox_record = EmailOutbox(
            recipient=new_user.email,
            encrypted_code=encrypt_email_code(code),
            email_type="verification",
            attempts=0,
            next_retry_at=now
        )

        db.add(outbox_record)

        # Save user, verification code, and email together
        db.commit()
        db.refresh(new_user)

    except Exception:
        db.rollback()
        raise

    # Try sending the email in the background
    background_tasks.add_task(process_pending_emails)

    return new_user



@router.post("/verify-email")
@limiter.limit("3/15 minutes")
def verify_email(
    request: Request,
    verification_data: EmailVerificationRequest,
    db: Session = Depends(get_db)
):
    # Find user
    user = db.query(User).filter(
    User.email == str(verification_data.email)
    ).first()


    if not user:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )

    if user.is_verified:
        raise HTTPException(
            status_code=400,
            detail="Email is already verified"
        )

    # Get latest verification code
    verification_record = (
        db.query(EmailVerificationCode)
        .filter(
            EmailVerificationCode.user_id == user.id,
            EmailVerificationCode.used_at.is_(None)
        )
        .order_by(EmailVerificationCode.id.desc())
        .first()
    )

    if not verification_record:
        raise HTTPException(
            status_code=400,
            detail="No active verification code found"
        )

    # Check expiration
    if verification_record.expires_at <= datetime.now(timezone.utc):
        verification_record.used_at = datetime.now(timezone.utc)
        db.commit()

        raise HTTPException(
            status_code=400,
            detail="Verification code has expired"
        )

    # Limit attempts to 3
    if verification_record.attempts >= 3:
        raise HTTPException(
            status_code=429,
            detail="Too many attempts. Request a new code."
        )

    # Check code
    submitted_hash = hash_verification_code(
        verification_data.code
    )

    verification_record.attempts += 1

    if submitted_hash != verification_record.code_hash:
        db.commit()

        raise HTTPException(
            status_code=400,
            detail="Invalid verification code"
        )

    # Activate account
    user.is_verified = True
    verification_record.used_at = datetime.now(timezone.utc)

    db.commit()

    return {
        "message": "Email verified successfully",
        "is_verified": True
    }



@router.post("/resend-code")
@limiter.limit("3/hour")
def resend_verification_code(
    request: Request,
    email: ResendVerificationRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(
        User.email == str(email.email)
    ).first()

    if not user:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )

    if user.is_verified:
        raise HTTPException(
            status_code=400,
            detail="Email is already verified"
        )

    now = datetime.now(timezone.utc)

    latest_record = (
        db.query(EmailVerificationCode)
        .filter(EmailVerificationCode.user_id == user.id)
        .order_by(EmailVerificationCode.id.desc())
        .first()
    )

    # Allow only one resend per 60 seconds
    if latest_record and now < latest_record.created_at + timedelta(seconds=60):
        raise HTTPException(
            status_code=429,
            detail="Please wait 60 seconds before requesting another code"
        )

    try:
        # Invalidate previous unused verification codes
        old_codes = (
            db.query(EmailVerificationCode)
            .filter(
                EmailVerificationCode.user_id == user.id,
                EmailVerificationCode.used_at.is_(None)
            )
            .all()
        )

        for old_code in old_codes:
            old_code.used_at = now

        # Remove old pending verification emails
        db.query(EmailOutbox).filter(
            EmailOutbox.recipient == user.email,
            EmailOutbox.email_type == "verification",
            EmailOutbox.sent_at.is_(None)
        ).delete(synchronize_session=False)

        # Generate a new verification code
        code = generate_verification_code()

        new_record = EmailVerificationCode(
            user_id=user.id,
            code_hash=hash_verification_code(code),
            expires_at=now + timedelta(minutes=10),
            created_at=now
        )

        db.add(new_record)

        # Save the new encrypted email in the outbox
        outbox_record = EmailOutbox(
            recipient=user.email,
            encrypted_code=encrypt_email_code(code),
            email_type="verification",
            attempts=0,
            next_retry_at=now
        )

        db.add(outbox_record)

        # Save all changes together
        db.commit()

    except Exception:
        db.rollback()
        raise

    background_tasks.add_task(process_pending_emails)

    return {
        "message": "A new verification code has been queued for delivery",
        "email": user.email
    }


@router.post("/login")
@limiter.limit("3/30 minutes")
def login_user(
    request: Request,
    login_data: UserLogin,
    db: Session = Depends(get_db)
):

    # Find user
    user = db.query(User).filter(
        (User.email == login_data.identifier) |
        (User.username == login_data.identifier)
    ).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username/email or password"
        )

    # Verify password
    if not verify_password(
        login_data.password,
        user.password_hash
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username/email or password"
        )

    # Check email verification
    if not user.is_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Please verify your email before logging in"
        )

    now = datetime.now(timezone.utc)

    # Create session family ID
    family_id = generate_token_family_id()

    # Create Access Token
    access_token = create_access_token(
        data={
            "sub": str(user.id),
            "ver": user.token_version,
            "sid": family_id
        }
    )

    # Create Refresh Token
    refresh_token = generate_refresh_token()



    # Set session expiration
    refresh_expires_at = now + timedelta(days=30)
    absolute_expires_at = now + timedelta(days=90)

    # Store hashed Refresh Token
    refresh_record = RefreshToken(
        user_id=user.id,
        token_hash=hash_refresh_token(refresh_token),
        family_id=family_id,
        expires_at=refresh_expires_at,
        absolute_expires_at=absolute_expires_at
    )

    db.add(refresh_record)
    db.commit()

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "refresh_expires_in": 30 * 24 * 60 * 60
    }

@router.post("/refresh")
def refresh_access_token(
    data: RefreshTokenRequest,
    db: Session = Depends(get_db)
):
    now = datetime.now(timezone.utc)

    # Hash the submitted Refresh Token
    submitted_hash = hash_refresh_token(data.refresh_token)

    stored_token = db.query(RefreshToken).filter(
        RefreshToken.token_hash == submitted_hash
    ).with_for_update().first()

    if stored_token is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Refresh Token"
        )

    # Detect reuse of an already revoked token
    if stored_token.revoked_at is not None:
        family_tokens = db.query(RefreshToken).filter(
            RefreshToken.family_id == stored_token.family_id,
            RefreshToken.revoked_at.is_(None)
        ).all()

        for token in family_tokens:
            token.revoked_at = now

        db.commit()

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh Token reuse detected. Session revoked."
        )

    # Check expiration
    if stored_token.expires_at <= now or stored_token.absolute_expires_at <= now:
        stored_token.revoked_at = now
        db.commit()

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh Token expired"
        )

    user = db.query(User).filter(
        User.id == stored_token.user_id
    ).first()

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found"
        )

    # Rotate Refresh Token
    stored_token.revoked_at = now

    new_refresh_token = generate_refresh_token()

    new_refresh_record = RefreshToken(
        user_id=user.id,
        token_hash=hash_refresh_token(new_refresh_token),
        family_id=stored_token.family_id,
        expires_at=min(
            now + timedelta(days=30),
            stored_token.absolute_expires_at
        ),
        absolute_expires_at=stored_token.absolute_expires_at
    )

    # Create new Access Token
    new_access_token = create_access_token(
        data={
            "sub": str(user.id),
            "ver": user.token_version,
            "sid": stored_token.family_id
        }
    )

    db.add(new_refresh_record)
    db.commit()

    return {
        "access_token": new_access_token,
        "refresh_token": new_refresh_token,
        "token_type": "bearer",
        "refresh_expires_in": int(
            (new_refresh_record.expires_at - now).total_seconds()
        )
    }

@router.get("/me", response_model=UserResponse)
def get_my_profile(
    current_user: User = Depends(get_current_user)
):
    return current_user



@router.post("/forgot-password")
@limiter.limit("3/30 minutes")
def forgot_password(
    request: Request,
    data: PasswordResetRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(
        User.email == data.email
    ).first()

    # Do not reveal whether the email exists
    if user is None:
        return {
            "message": "If the email exists, a reset code will be sent."
        }

    try:
        now = datetime.now(timezone.utc)

        # Invalidate previous unused reset codes
        old_codes = db.query(PasswordResetCode).filter(
            PasswordResetCode.user_id == user.id,
            PasswordResetCode.used_at.is_(None)
        ).all()

        for old_code in old_codes:
            old_code.used_at = now

        # Remove old pending password reset emails
        db.query(EmailOutbox).filter(
            EmailOutbox.recipient == user.email,
            EmailOutbox.email_type == "password_reset",
            EmailOutbox.sent_at.is_(None)
        ).delete(synchronize_session=False)

        # Generate a new reset code
        code = generate_verification_code()

        reset_code = PasswordResetCode(
            user_id=user.id,
            code_hash=hash_verification_code(code),
            expires_at=now + timedelta(minutes=10)
        )

        db.add(reset_code)

        # Save the encrypted email in the outbox
        outbox_record = EmailOutbox(
            recipient=user.email,
            encrypted_code=encrypt_email_code(code),
            email_type="password_reset",
            attempts=0,
            next_retry_at=now
        )

        db.add(outbox_record)

        # Save reset code and email together
        db.commit()

    except Exception:
        db.rollback()
        raise

    # Process pending emails in the background
    background_tasks.add_task(process_pending_emails)

    return {
        "message": "If the email exists, a reset code will be sent."
    }















@router.post("/reset-password")
def reset_password(
    data: PasswordResetConfirm,
    db: Session = Depends(get_db)
):


    user = db.query(User).filter(
        User.email == data.email
    ).with_for_update().first()

    if user is None:
        raise HTTPException(
            status_code=400,
            detail="Invalid email or verification code"
        )

    reset_code = db.query(PasswordResetCode).filter(
        PasswordResetCode.user_id == user.id,
        PasswordResetCode.used_at.is_(None)
    ).order_by(
        PasswordResetCode.id.desc()
    ).with_for_update().first()

    if reset_code is None:
        raise HTTPException(
            status_code=400,
            detail="No valid reset code found"
        )

    now = datetime.now(timezone.utc)

    if reset_code.expires_at <= now:
        raise HTTPException(
            status_code=400,
            detail="Verification code has expired"
        )

    if reset_code.attempts >= 5:
        raise HTTPException(
            status_code=400,
            detail="Too many attempts"
        )

    if hash_verification_code(data.code) != reset_code.code_hash:
        reset_code.attempts += 1
        db.commit()

        raise HTTPException(
            status_code=400,
            detail="Invalid verification code"
        )

    # Change password
    user.password_hash = hash_password(data.new_password)

    # Invalidate all existing Access Tokens
    user.token_version += 1

    # Revoke all active Refresh Tokens
    active_refresh_tokens = db.query(RefreshToken).filter(
        RefreshToken.user_id == user.id,
        RefreshToken.revoked_at.is_(None)
    ).all()

    for refresh_record in active_refresh_tokens:
        refresh_record.revoked_at = now

    # Mark reset code as used
    reset_code.used_at = now

    db.commit()

    return {
        "message": "Password reset successfully"
    }



@router.post("/logout")
def logout(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    token = credentials.credentials

    payload = jwt.decode(
        token,
        settings.SECRET_KEY,
        algorithms=[settings.ALGORITHM]
    )

    now = datetime.now(timezone.utc)

    # Delete expired revoked tokens
    db.query(RevokedToken).filter(
        RevokedToken.expires_at <= now
    ).delete(synchronize_session=False)

    # Revoke the current Access Token
    expires_at = datetime.fromtimestamp(
        payload["exp"],
        tz=timezone.utc
    )

    stmt = insert(RevokedToken).values(
        token=token,
        expires_at=expires_at
    ).on_conflict_do_nothing(
        index_elements=[RevokedToken.token]
    )

    db.execute(stmt)




    # Revoke all Refresh Tokens in the same session
    family_id = payload.get("sid")

    if family_id:
        active_refresh_tokens = db.query(RefreshToken).filter(
            RefreshToken.family_id == family_id,
            RefreshToken.revoked_at.is_(None)
        ).all()

        for refresh_record in active_refresh_tokens:
            refresh_record.revoked_at = now

    db.commit()

    return {"message": "Logged out successfully"}