import hashlib
import hmac


def verify_signature(secret: str | None, body: bytes, header: str) -> bool:
    if not secret or not header.startswith("sha256="):
        return False
    digest = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest("sha256=" + digest, header)
