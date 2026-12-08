from cryptography.fernet import Fernet

from app.database import settings


fernet = Fernet(
    settings.EMAIL_ENCRYPTION_KEY.encode()
)


def encrypt_email_code(code: str) -> str:
    encrypted = fernet.encrypt(code.encode())
    return encrypted.decode()


def decrypt_email_code(encrypted_code: str) -> str:
    decrypted = fernet.decrypt(encrypted_code.encode())
    return decrypted.decode()