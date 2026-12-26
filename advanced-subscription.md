# Advanced subscription rooms

This fork can gate selected rooms behind a subscription entitlement token,
for use with the session-desktop advanced-subscription fork. It is disabled
by default; without configuration the server behaves like upstream PySOGS.

## How it works

- The subscription issuer signs short-lived Ed25519 entitlement tokens:
  `v1.<base64url(canonical-json-claims)>.<base64url(signature)>`.
- Claims include audience (`aud`), scope (`community:advanced`), subject
  (`sub`), issued-at/expiry (`iat`/`exp`), and a token id (`jti`).
- The subject must be the user's blinded Session ID for this server
  (`15...`, as presented in `X-SOGS-Pubkey`). The server never needs the
  user's main Session ID or payment identity.
- Clients send the token in the `X-Advanced-Entitlement` header alongside
  the normal `X-SOGS-*` authentication headers, including on batch
  requests (the header applies to the outer request).
- For configured advanced rooms, the server requires a valid token for:
  room info, message polling/reading, reactions, posting, editing,
  deleting own messages, and file uploads/downloads.
- Room listing still shows advanced rooms, with `advanced: true`,
  `required_scope`, `entitlement_required`, and effective
  read/write/upload flags.
- Moderators/admins bypass the gate by default so they can keep moderating
  if their own subscription lapses. Set `moderator_bypass = no` to disable.
- Legacy endpoints cannot present a blinded-subject token, so advanced
  rooms are denied there (moderators excepted).
- When enabled, `/capabilities` advertises `entitlement-v1`.

Failures return HTTP 403 with a stable reason prefix, for example
`ENTITLEMENT_REQUIRED`, `ENTITLEMENT_EXPIRED`,
`ENTITLEMENT_WRONG_AUDIENCE`, `ENTITLEMENT_SCOPE_MISSING`,
`ENTITLEMENT_SUBJECT_MISMATCH`, or `ENTITLEMENT_BAD_SIGNATURE`.

## Configuration

Add to `sogs.ini`:

```ini
[advanced_subscription]
enabled = yes
audience = advanced-sogs-1
scope = community:advanced
issuer_ed_pk = <64 hex chars: issuer Ed25519 public key>
rooms = lobby, announcements
moderator_bypass = yes
```

- `rooms` is a comma/space-separated list of room tokens, or `*` for all
  rooms on the server.
- `audience` must match the audience the issuer puts in tokens for this
  server and the id the client registry uses for this server.
- Keep the issuer private key off this server. This server only needs the
  issuer public key.

## Issuing tokens

The session-desktop fork's `advanced-mvp/issuer.mjs` demo issuer produces
compatible tokens. A production deployment should replace it with a
subscription service that authenticates the subscriber/device, issues
short-lived per-server tokens, and handles cancellation, refunds,
revocation (via short expiry and/or a denylist), and abuse.

## Security notes

- Client-side gating is only UX. This server-side check is the enforcement.
- Tokens are bearer credentials bound to a blinded identity; the existing
  signed `X-SOGS-*` request authentication proves possession of that
  identity for each request, which prevents replay under another identity.
- Use short token lifetimes (hours, not months) so cancellation and
  chargebacks take effect quickly.
- Do not log entitlement tokens.
