import base64
import json
import time

import pytest
from nacl.signing import SigningKey

from sogs import advanced, config


def issue_token(
    issuer, *, audience='advanced-sogs-1', scope='community:advanced', subject='15abc', ttl=3600
):
    now = int(time.time())
    claims = {
        'iss': 'advanced-entitlement-issuer-v1',
        'aud': audience,
        'scope': [scope],
        'sub': subject,
        'iat': now,
        'exp': now + ttl,
        'jti': 'test-token',
        'quotaClass': 'standard',
        'version': 1,
    }
    payload = (
        base64.urlsafe_b64encode(advanced.canonical_json(claims).encode()).decode().rstrip('=')
    )
    signing_input = f'v1.{payload}'
    signature = issuer.sign(signing_input.encode()).signature
    sig = base64.urlsafe_b64encode(signature).decode().rstrip('=')
    return f'{signing_input}.{sig}'


def test_verify_token_ok():
    issuer = SigningKey.generate()
    token = issue_token(issuer)
    claims = advanced.verify_token(
        token,
        issuer_public_key_hex=issuer.verify_key.encode().hex(),
        audience='advanced-sogs-1',
        scope='community:advanced',
        subject='15abc',
    )
    assert claims['sub'] == '15abc'


@pytest.mark.parametrize(
    'overrides,expected',
    [
        ({'subject': '15other'}, 'ENTITLEMENT_SUBJECT_MISMATCH'),
        ({'audience': 'advanced-files-1'}, 'ENTITLEMENT_WRONG_AUDIENCE'),
        ({'scope': 'files:advanced-upload'}, 'ENTITLEMENT_SCOPE_MISSING'),
        ({'ttl': -10}, 'ENTITLEMENT_EXPIRED'),
    ],
)
def test_verify_token_rejections(overrides, expected):
    issuer = SigningKey.generate()
    token = issue_token(issuer, **overrides)
    with pytest.raises(advanced.EntitlementError) as exc:
        advanced.verify_token(
            token,
            issuer_public_key_hex=issuer.verify_key.encode().hex(),
            audience='advanced-sogs-1',
            scope='community:advanced',
            subject='15abc',
        )
    assert exc.value.reason == expected


def test_verify_token_bad_signature_and_malformed():
    issuer = SigningKey.generate()
    other = SigningKey.generate()
    token = issue_token(issuer)
    with pytest.raises(advanced.EntitlementError) as exc:
        advanced.verify_token(
            token,
            issuer_public_key_hex=other.verify_key.encode().hex(),
            audience='advanced-sogs-1',
            scope='community:advanced',
            subject='15abc',
        )
    assert exc.value.reason == 'ENTITLEMENT_BAD_SIGNATURE'

    with pytest.raises(advanced.EntitlementError) as exc:
        advanced.verify_token(
            'not-a-token',
            issuer_public_key_hex=issuer.verify_key.encode().hex(),
            audience='advanced-sogs-1',
            scope='community:advanced',
            subject='15abc',
        )
    assert exc.value.reason == 'ENTITLEMENT_MALFORMED'


def test_room_requires_entitlement_config(monkeypatch):
    monkeypatch.setattr(config, 'ADVANCED_SUBSCRIPTION_ENABLED', False)
    monkeypatch.setattr(config, 'ADVANCED_SUBSCRIPTION_ROOMS', {'lobby'})
    assert not advanced.room_requires_entitlement('lobby')

    monkeypatch.setattr(config, 'ADVANCED_SUBSCRIPTION_ENABLED', True)
    assert advanced.room_requires_entitlement('lobby')
    assert not advanced.room_requires_entitlement('general')

    monkeypatch.setattr(config, 'ADVANCED_SUBSCRIPTION_ROOMS', {'*'})
    assert advanced.room_requires_entitlement('anything')


def test_advanced_room_gating(client, room, blind_user):
    import sogs.routes  # noqa: F401  (registers blueprints)
    from auth import x_sogs_for
    from util import config_override

    issuer = SigningKey.generate()
    token = issue_token(issuer, subject=blind_user.session_id)
    url = '/room/test-room/messages/since/0'

    with config_override(
        ADVANCED_SUBSCRIPTION_ENABLED=True,
        ADVANCED_SUBSCRIPTION_ISSUER_ED_PK=issuer.verify_key.encode().hex(),
        ADVANCED_SUBSCRIPTION_ROOMS={'test-room'},
    ):
        # No entitlement: polling an advanced room is forbidden.
        r = client.get(url, headers=x_sogs_for(blind_user, 'GET', url))
        assert r.status_code == 403
        assert b'ENTITLEMENT_REQUIRED' in r.data

        # Valid entitlement bound to the blinded id: allowed.
        headers = x_sogs_for(blind_user, 'GET', url)
        headers['X-Advanced-Entitlement'] = token
        r = client.get(url, headers=headers)
        assert r.status_code == 200

        # Room info advertises the advanced gate.
        r = client.get('/rooms', headers=x_sogs_for(blind_user, 'GET', '/rooms'))
        assert r.status_code == 200
        info = [x for x in r.json if x['token'] == 'test-room'][0]
        assert info['advanced'] is True
        assert info['entitlement_required'] is True
        assert info['read'] is False
