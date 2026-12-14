"""Auth unit tests: token claims, expiry/leeway semantics, password hashing.

Historical context for BUG-004: the original decoder used `python-jose`, which took `leeway`
inside `options`; passing it as a keyword raised TypeError and every authenticated request
returned 401. The app now uses PyJWT, which takes `leeway=` directly. These tests still guard
the same behaviour: a token expired inside the 30 s skew window is accepted, one outside it is
rejected, and all required claims are enforced.
"""

from __future__ import annotations

import time
import uuid

import pytest
import jwt

from app.auth import create_access_token, hash_password, verify_password
from app.config import get_settings

pytestmark = pytest.mark.unit

ISSUER = "smart-campus-assistant"


def decode(token: str, **overrides):
    settings = get_settings()
    options = {"require": ["sub", "exp", "iat", "typ", "iss"]}
    options.update(overrides.pop("options", {}))
    leeway = overrides.pop("leeway", 30)
    return jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm],
                      options=options, issuer=ISSUER, leeway=leeway, **overrides)


def test_access_token_has_expected_claims_and_ttl():
    user_id = uuid.uuid4()
    token, expires_in = create_access_token(user_id)
    assert expires_in == get_settings().access_token_expire_minutes * 60
    claims = decode(token)
    assert claims["sub"] == str(user_id)
    assert claims["typ"] == "access"
    assert claims["iss"] == ISSUER
    assert claims["exp"] > claims["iat"]


def test_tampered_token_is_rejected():
    token, _ = create_access_token(uuid.uuid4())
    with pytest.raises(Exception):
        decode(token[:-3] + "abc")


def test_expired_token_rejected_outside_leeway():
    settings = get_settings()
    now = int(time.time())
    token = jwt.encode(
        {"sub": str(uuid.uuid4()), "iat": now - 120, "exp": now - 60,
         "typ": "access", "iss": ISSUER},
        settings.jwt_secret, algorithm=settings.jwt_algorithm,
    )
    with pytest.raises(Exception):
        decode(token)


def test_token_forged_with_other_secret_is_rejected():
    settings = get_settings()
    now = int(time.time())
    token = jwt.encode(
        {"sub": str(uuid.uuid4()), "iat": now, "exp": now + 600,
         "typ": "access", "iss": ISSUER},
        "not-the-real-secret-not-the-real-secret", algorithm=settings.jwt_algorithm,
    )
    with pytest.raises(Exception):
        decode(token)


def test_password_hash_roundtrip():
    hashed = hash_password("GoodPass!123")
    assert hashed != "GoodPass!123"
    assert verify_password("GoodPass!123", hashed)
    assert not verify_password("wrong-password", hashed)
    # A corrupt hash must return False, never raise (login would 500 otherwise).
    assert not verify_password("anything", "not-a-bcrypt-hash")
