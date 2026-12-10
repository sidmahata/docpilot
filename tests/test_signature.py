import hashlib
import hmac

from docpilot.signature import verify_signature

SECRET = "test-secret"
BODY = b'{"action": "opened"}'


def sign(body: bytes, secret: str = SECRET) -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def test_a_correct_signature_is_accepted():
    assert verify_signature(SECRET, BODY, sign(BODY))


def test_a_changed_body_is_rejected():
    assert not verify_signature(SECRET, BODY + b" ", sign(BODY))


def test_a_signature_made_with_another_secret_is_rejected():
    assert not verify_signature(SECRET, BODY, sign(BODY, secret="wrong"))


def test_everything_is_rejected_when_no_secret_is_configured():
    assert not verify_signature(None, BODY, sign(BODY))
    assert not verify_signature("", BODY, sign(BODY))


def test_a_missing_or_malformed_header_is_rejected():
    assert not verify_signature(SECRET, BODY, "")
    assert not verify_signature(SECRET, BODY, sign(BODY).removeprefix("sha256="))
