import json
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
