import base64
import hashlib
from typing import Optional
from django.conf import settings
from cryptography.fernet import Fernet, InvalidToken

def _get_fernet_key() -> bytes:
    """
    Derives a deterministic 32-byte base64-urlsafe encryption key
    from Django's SECRET_KEY or an explicit TOKEN_ENCRYPTION_KEY setting.
    """
    custom_key = getattr(settings, 'TOKEN_ENCRYPTION_KEY', None)
    if custom_key:
        if isinstance(custom_key, str):
            custom_key = custom_key.encode('utf-8')
        if len(custom_key) == 44 and custom_key.endswith(b'='):
            return custom_key
        # If not already fernet format, derive 32 bytes and base64 encode
        derived = hashlib.sha256(custom_key).digest()
        return base64.urlsafe_b64encode(derived)
    
    # Derive deterministically from SECRET_KEY
    secret = settings.SECRET_KEY.encode('utf-8')
    derived = hashlib.sha256(secret).digest()
    return base64.urlsafe_b64encode(derived)

def encrypt_token(raw_token: Optional[str]) -> Optional[str]:
    """
    Encrypts sensitive tokens at rest using AES-128-CBC with HMAC-SHA256 (Fernet).
    Never exposes raw tokens in logs or unencrypted database columns.
    """
    if not raw_token:
        return None
    fernet = Fernet(_get_fernet_key())
    encrypted_bytes = fernet.encrypt(raw_token.encode('utf-8'))
    return encrypted_bytes.decode('utf-8')

def decrypt_token(encrypted_token: Optional[str]) -> Optional[str]:
    """
    Decrypts encrypted tokens at rest.
    Raises ValueError on token tampering or invalid key.
    """
    if not encrypted_token:
        return None
    try:
        fernet = Fernet(_get_fernet_key())
        decrypted_bytes = fernet.decrypt(encrypted_token.encode('utf-8'))
        return decrypted_bytes.decode('utf-8')
    except InvalidToken:
        raise ValueError("Invalid or tampered ciphertext: failed to decrypt token.")

