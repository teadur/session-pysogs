"""Advanced-subscription entitlement verification.

This implements the server side of the entitlement token used by the
session-desktop advanced-subscription fork:

    v1.<base64url(canonical-json-claims)>.<base64url(ed25519-signature)>

The signature is over the ASCII bytes of ``v1.<base64url-claims>`` and is
made by the subscription issuer's Ed25519 key.  Claims are audience-,
scope-, subject- and expiry-bound.  For SOGS the subject must be the
blinded Session ID presented in ``X-SOGS-Pubkey`` (``15...``), so a token
cannot be replayed under a different community identity and the server
never needs the user's main Session ID or payment identity.

Advanced gating is disabled unless ``[advanced_subscription] enabled``
is set in sogs.ini.  When enabled, only the configured rooms (or all
rooms, with ``rooms = *``) require an entitlement.
"""

from . import config

import base64
import json
import time

from nacl.signing import VerifyKey
import nacl.exceptions


class EntitlementError(Exception):
    """Raised with a stable machine-readable reason code."""

    def __init__(self, reason):
        super().__init__(reason)
        self.reason = reason


def canonical_json(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False)


def _b64url_decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + '=' * (-len(value) % 4))


def parse_token(token):
    if not token or not isinstance(token, str):
        raise EntitlementError('ENTITLEMENT_REQUIRED')
    parts = token.strip().split('.')
    if len(parts) != 3 or parts[0] != 'v1':
        raise EntitlementError('ENTITLEMENT_MALFORMED')
    try:
        claims_json = _b64url_decode(parts[1]).decode('utf-8')
        claims = json.loads(claims_json)
        signature = _b64url_decode(parts[2])
    except Exception:
        raise EntitlementError('ENTITLEMENT_MALFORMED')
    if not isinstance(claims, dict) or canonical_json(claims) != claims_json:
        raise EntitlementError('ENTITLEMENT_MALFORMED')
    if len(signature) != 64:
        raise EntitlementError('ENTITLEMENT_MALFORMED')
    return claims, f'{parts[0]}.{parts[1]}'.encode('ascii'), signature


def verify_token(token, *, issuer_public_key_hex, audience, scope, subject, now=None):
    """Verify an entitlement token; returns claims or raises EntitlementError."""
    claims, signing_input, signature = parse_token(token)

    try:
        issuer_key = VerifyKey(bytes.fromhex(issuer_public_key_hex))
    except Exception:
        raise EntitlementError('ENTITLEMENT_ISSUER_NOT_CONFIGURED')
    try:
        issuer_key.verify(signing_input, signature)
    except nacl.exceptions.BadSignatureError:
        raise EntitlementError('ENTITLEMENT_BAD_SIGNATURE')

    if claims.get('version') != 1:
        raise EntitlementError('ENTITLEMENT_MALFORMED')
    if claims.get('aud') != audience:
        raise EntitlementError('ENTITLEMENT_WRONG_AUDIENCE')
    scopes = claims.get('scope')
    if not isinstance(scopes, list) or scope not in scopes:
        raise EntitlementError('ENTITLEMENT_SCOPE_MISSING')
    now = time.time() if now is None else now
    iat = claims.get('iat')
    exp = claims.get('exp')
    if not isinstance(iat, (int, float)) or not isinstance(exp, (int, float)):
        raise EntitlementError('ENTITLEMENT_MALFORMED')
    if iat > now + 300:
        raise EntitlementError('ENTITLEMENT_MALFORMED')
    if exp <= now:
        raise EntitlementError('ENTITLEMENT_EXPIRED')
    if subject is not None and claims.get('sub') != subject:
        raise EntitlementError('ENTITLEMENT_SUBJECT_MISMATCH')
    return claims


def advanced_enabled() -> bool:
    return bool(getattr(config, 'ADVANCED_SUBSCRIPTION_ENABLED', False))


def room_requires_entitlement(room_token: str) -> bool:
    if not advanced_enabled():
        return False
    rooms = getattr(config, 'ADVANCED_SUBSCRIPTION_ROOMS', set())
    return '*' in rooms or room_token in rooms


def verify_request_entitlement(token, *, subject):
    """Verify a request token against the configured issuer/audience/scope."""
    if not advanced_enabled():
        return None
    issuer = getattr(config, 'ADVANCED_SUBSCRIPTION_ISSUER_ED_PK', '') or ''
    if len(issuer) != 64:
        raise EntitlementError('ENTITLEMENT_ISSUER_NOT_CONFIGURED')
    return verify_token(
        token,
        issuer_public_key_hex=issuer,
        audience=config.ADVANCED_SUBSCRIPTION_AUDIENCE,
        scope=config.ADVANCED_SUBSCRIPTION_SCOPE,
        subject=subject,
    )
