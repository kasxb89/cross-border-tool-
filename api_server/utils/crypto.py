import os
import base64
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from config import get_settings


def _get_key() -> bytes:
    settings = get_settings()
    key_b64 = settings.encryption_key
    if not key_b64 or key_b64.startswith("changeme"):
        key_b64 = base64.b64encode(b"dev-key-not-secure--must-change-!!").decode()
    return base64.b64decode(key_b64)


def encrypt(plaintext: str) -> str:
    """AES-256-GCM 加密，返回 base64(iv + ciphertext + tag)"""
    key = _get_key()
    aesgcm = AESGCM(key)
    nonce = os.urandom(12)
    ciphertext = aesgcm.encrypt(nonce, plaintext.encode("utf-8"), None)
    return base64.b64encode(nonce + ciphertext).decode("utf-8")


def decrypt(encrypted: str) -> str:
    """AES-256-GCM 解密"""
    key = _get_key()
    aesgcm = AESGCM(key)
    raw = base64.b64decode(encrypted)
    nonce, ciphertext = raw[:12], raw[12:]
    return aesgcm.decrypt(nonce, ciphertext, None).decode("utf-8")
