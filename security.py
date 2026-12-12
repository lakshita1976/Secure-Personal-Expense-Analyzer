"""Encryption and token helpers (replaces S3 server-side encryption SSE-S3).

Data at rest is encrypted with Fernet (AES-128-CBC + HMAC-SHA256):
  * the `note` field of every expense in the database
  * every raw / processed JSON object written to storage/expenses/
The key is kept in .encryption_key (never pushed to GitHub). Keep a backup of it:
without the key, encrypted notes and files cannot be read.
"""
import hashlib
import os
import secrets

from cryptography.fernet import Fernet, InvalidToken

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
KEY_PATH = os.path.join(BASE_DIR, ".encryption_key")
ALGORITHM = "Fernet (AES-128-CBC + HMAC-SHA256)"


def _load_key():
    if os.environ.get("ENCRYPTION_KEY"):
        return os.environ["ENCRYPTION_KEY"].encode()
    if not os.path.exists(KEY_PATH):
        with open(KEY_PATH, "wb") as f:
            f.write(Fernet.generate_key())
    with open(KEY_PATH, "rb") as f:
        return f.read().strip()


FERNET = Fernet(_load_key())


def encrypt(text):
    return FERNET.encrypt(str(text).encode()).decode() if text else ""


def decrypt(text):
    if not text:
        return ""
    try:
        return FERNET.decrypt(str(text).encode()).decode()
    except (InvalidToken, ValueError):
        return text  # value was stored before encryption was enabled


def is_encrypted(text):
    return bool(text) and str(text).startswith("gAAAAA")


def encrypt_bytes(data: bytes) -> bytes:
    return FERNET.encrypt(data)


def decrypt_bytes(data: bytes) -> bytes:
    return FERNET.decrypt(data)


def new_token():
    return secrets.token_urlsafe(32)


def hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()
