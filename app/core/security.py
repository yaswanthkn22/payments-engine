import json
import secrets
import hashlib
from typing import Dict, Any
from cryptography.fernet import Fernet
from app.core.config import settings

def _get_fernet() -> Fernet:
    key = settings.ENCRYPTION_KEY
    if isinstance(key, str):
        key = key.encode()
    return Fernet(key)

def encrypt_credentials(data: Dict[str, Any]) -> str:
    """Encrypts a dictionary of credentials into a base64 Fernet token."""
    fernet = _get_fernet()
    raw_json = json.dumps(data)
    encrypted_bytes = fernet.encrypt(raw_json.encode("utf-8"))
    return encrypted_bytes.decode("utf-8")

def decrypt_credentials(token: str) -> Dict[str, Any]:
    """Decrypts a base64 Fernet token back into a dictionary."""
    fernet = _get_fernet()
    decrypted_bytes = fernet.decrypt(token.encode("utf-8"))
    return json.loads(decrypted_bytes.decode("utf-8"))

def hash_api_key(api_key: str) -> str:
    """Computes a one-way SHA-256 hash of an API key for secure storage."""
    return hashlib.sha256(api_key.strip().encode("utf-8")).hexdigest()

def generate_api_key(prefix: str = "pe_live") -> tuple[str, str, str]:
    """
    Generates a secure, random API key:
    Returns (raw_api_key, key_prefix, key_hash).
    - raw_api_key: 'pe_live_...' (returned to client ONCE)
    - key_prefix: 'pe_live_a1b2c3d4' (stored for dashboard display)
    - key_hash: sha256(raw_api_key) (stored for lookups)
    """
    random_part = secrets.token_hex(20)
    raw_api_key = f"{prefix}_{random_part}"
    key_prefix = raw_api_key[:16]
    key_hash = hash_api_key(raw_api_key)
    return raw_api_key, key_prefix, key_hash

# --- Password Hashing (PBKDF2-HMAC-SHA256) ---

def hash_password(password: str) -> tuple[str, str]:
    """
    Hashes a password with PBKDF2-HMAC-SHA256 and a random salt.
    Returns (password_hash, salt).
    """
    salt = secrets.token_hex(16)
    key = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000)
    return key.hex(), salt

def verify_password(password: str, password_hash: str, salt: str) -> bool:
    """Verifies a password against the stored hash and salt."""
    key = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000)
    import hmac
    return hmac.compare_digest(key.hex(), password_hash)

# --- Pure Python HS256 JWT Token Utilities ---

def _b64url_encode(data: bytes) -> str:
    import base64
    return base64.urlsafe_b64encode(data).decode("utf-8").rstrip("=")

def _b64url_decode(s: str) -> bytes:
    import base64
    rem = len(s) % 4
    if rem > 0:
        s += "=" * (4 - rem)
    return base64.urlsafe_b64decode(s.encode("utf-8"))

def create_jwt_token(payload: dict, secret: str = None, expires_in_seconds: int = 86400) -> str:
    """Creates a signed HS256 JWT token with an expiration timestamp."""
    import time, hmac
    if secret is None:
        secret = settings.JWT_SECRET_KEY

    header = {"alg": "HS256", "typ": "JWT"}
    token_payload = dict(payload)
    token_payload["exp"] = int(time.time()) + expires_in_seconds
    token_payload["iat"] = int(time.time())

    h_b64 = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    p_b64 = _b64url_encode(json.dumps(token_payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{h_b64}.{p_b64}".encode("utf-8")

    signature = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    s_b64 = _b64url_encode(signature)

    return f"{h_b64}.{p_b64}.{s_b64}"

def decode_jwt_token(token: str, secret: str = None) -> dict:
    """
    Decodes and cryptographically verifies an HS256 JWT token.
    Raises ValueError on invalid signature or expiration.
    """
    import time, hmac
    if secret is None:
        secret = settings.JWT_SECRET_KEY

    parts = token.strip().split(".")
    if len(parts) != 3:
        raise ValueError("Invalid JWT token format.")

    h_b64, p_b64, s_b64 = parts
    signing_input = f"{h_b64}.{p_b64}".encode("utf-8")
    expected_sig = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    actual_sig = _b64url_decode(s_b64)

    if not hmac.compare_digest(expected_sig, actual_sig):
        raise ValueError("Invalid JWT signature.")

    payload = json.loads(_b64url_decode(p_b64).decode("utf-8"))

    exp = payload.get("exp")
    if exp and exp < time.time():
        raise ValueError("JWT token has expired.")

    return payload

