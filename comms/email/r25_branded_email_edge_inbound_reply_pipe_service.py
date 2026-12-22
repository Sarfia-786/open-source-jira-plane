"""Service layer with real RSA-SHA256 DKIM and HMAC reply tokens (R40-F26)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
from datetime import datetime, timezone
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

from comms.email.r25_branded_email_edge_inbound_reply_pipe_schema import (
    EVENT_TYPE,
    FEATURE_ID,
    SCHEMA_VERSION,
    SLA_ENQUEUE_MS,
    validate_branded_email_payload,
    validate_non_empty_str,
)

_CACHED_PRIVATE_KEY: rsa.RSAPrivateKey | None = None
_CACHED_REPLY_SECRET: bytes | None = None


def _get_private_key(
    private_key_pem: bytes | None = None,
) -> rsa.RSAPrivateKey:
    """Return provided RSA private key or cached 2048-bit process key."""
    global _CACHED_PRIVATE_KEY
    if private_key_pem is not None:
        loaded = serialization.load_pem_private_key(
            private_key_pem,
            password=None,
        )
        if not isinstance(loaded, rsa.RSAPrivateKey):
            raise ValueError("private_key_pem must contain an RSA key")
        return loaded
    if _CACHED_PRIVATE_KEY is None:
        _CACHED_PRIVATE_KEY = rsa.generate_private_key(
            public_exponent=65537,
            key_size=2048,
        )
    return _CACHED_PRIVATE_KEY


def get_public_key_pem(private_key_pem: bytes | None = None) -> bytes:
    """Return PEM-encoded public key for DKIM verification."""
    private_key = _get_private_key(private_key_pem)
    return private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )


def _get_reply_secret(secret: bytes | None = None) -> bytes:
    """Return explicit secret, env secret, or cached random 32-byte key."""
    global _CACHED_REPLY_SECRET
    if secret is not None:
        return secret
    env_secret = os.environ.get("KESTREL_EMAIL_REPLY_SECRET")
    if env_secret:
        return env_secret.encode("utf-8")
    if _CACHED_REPLY_SECRET is None:
        _CACHED_REPLY_SECRET = secrets.token_bytes(32)
    return _CACHED_REPLY_SECRET


def canonical_json(data: Any) -> str:
    """Serialize data deterministically for cryptographic hashing."""
    return json.dumps(data, sort_keys=True, separators=(",", ":"))


def compute_sha256_hex(raw: bytes | str) -> str:
    """Compute SHA-256 hex digest of bytes or UTF-8 string."""
    payload = raw.encode("utf-8") if isinstance(raw, str) else raw
    return hashlib.sha256(payload).hexdigest()


def sign_dkim(
    *,
    sender_domain: str,
    dkim_selector: str,
    from_address: str,
    to_addresses: tuple[str, ...],
    subject: str,
    body_text: str,
    private_key_pem: bytes | None = None,
) -> tuple[str, str, bytes, str]:
    """Sign email headers and body with RSA-SHA256 DKIM."""
    body_bytes = body_text.encode("utf-8")
    body_digest = hashlib.sha256(body_bytes).digest()
    body_sha256 = body_digest.hex()
    bh_b64 = base64.b64encode(body_digest).decode("ascii")

    signed_headers = "from:to:subject"
    dkim_prefix = (
        f"v=1; a=rsa-sha256; c=relaxed/relaxed; "
        f"d={sender_domain}; s={dkim_selector}; "
        f"h={signed_headers}; bh={bh_b64}; b="
    )
    canonical_headers = (
        f"from:{from_address}\r\n"
        f"to:{','.join(to_addresses)}\r\n"
        f"subject:{subject}\r\n"
        f"dkim-signature:{dkim_prefix}"
    )
    signing_input = canonical_headers.encode("utf-8")

    private_key = _get_private_key(private_key_pem)
    signature = private_key.sign(
        signing_input,
        padding.PKCS1v15(),
        hashes.SHA256(),
    )
    sig_b64 = base64.b64encode(signature).decode("ascii")
    dkim_header = f"DKIM-Signature: {dkim_prefix}{sig_b64}"
    return dkim_header, body_sha256, signing_input, sig_b64


def verify_dkim_signature(
    signing_input: bytes,
    signature_b64: str,
    public_key_pem: bytes | None = None,
) -> bool:
    """Verify an RSA-SHA256 DKIM signature against a public key."""
    try:
        signature = base64.b64decode(signature_b64.encode("ascii"))
        if public_key_pem is not None:
            public_key = serialization.load_pem_public_key(public_key_pem)
        else:
            public_key = _get_private_key().public_key()
        if not isinstance(public_key, rsa.RSAPublicKey):
            return False
        public_key.verify(
            signature,
            signing_input,
            padding.PKCS1v15(),
            hashes.SHA256(),
        )
        return True
    except (InvalidSignature, ValueError, TypeError):
        return False


def generate_reply_to_token(
    *,
    tenant_id: str,
    thread_id: str,
    sender_domain: str,
    secret: bytes | None = None,
) -> str:
    """Generate an HMAC-SHA256 inbound reply-to token."""
    key = _get_reply_secret(secret)
    message = f"{tenant_id}:{thread_id}:{sender_domain}".encode("utf-8")
    return hmac.new(key, message, hashlib.sha256).hexdigest()


def verify_reply_to_token(
    token: str,
    *,
    tenant_id: str,
    thread_id: str,
    sender_domain: str,
    secret: bytes | None = None,
) -> bool:
    """Verify an inbound reply-to token in constant time."""
    if not isinstance(token, str) or not token:
        return False
    expected = generate_reply_to_token(
        tenant_id=tenant_id,
        thread_id=thread_id,
        sender_domain=sender_domain,
        secret=secret,
    )
    return hmac.compare_digest(token, expected)


def enforce_mta_sts_policy(
    *,
    sender_domain: str,
    mta_sts_mode: str,
) -> tuple[bool, str]:
    """Compute MTA-STS TLS requirement and deterministic policy ID."""
    tls_required = mta_sts_mode == "enforce"
    policy_doc = (
        f"version:STSv1;mode:{mta_sts_mode};"
        f"domain:{sender_domain};tls_required:{str(tls_required).lower()}"
    )
    return tls_required, compute_sha256_hex(policy_doc)


def process_branded_email_edge(
    *,
    tenant_id: str,
    actor_id: str,
    payload: dict[str, Any],
    private_key_pem: bytes | None = None,
    public_key_pem: bytes | None = None,
    reply_secret: bytes | None = None,
) -> dict[str, Any]:
    """Execute R40-F26 DKIM signing, MTA-STS enforcement, and reply pipe."""
    tenant = validate_non_empty_str(tenant_id, "tenant_id")
    actor = validate_non_empty_str(actor_id, "actor_id")
    req = validate_branded_email_payload(payload)

    dkim_header, body_sha256, signing_input, sig_b64 = sign_dkim(
        sender_domain=req.sender_domain,
        dkim_selector=req.dkim_selector,
        from_address=req.from_address,
        to_addresses=req.to_addresses,
        subject=req.subject,
        body_text=req.body_text,
        private_key_pem=private_key_pem,
    )
    verify_pem = (
        public_key_pem
        if public_key_pem is not None
        else get_public_key_pem(private_key_pem)
    )
    dkim_verified = verify_dkim_signature(
        signing_input,
        sig_b64,
        public_key_pem=verify_pem,
    )

    tls_required, mta_sts_policy_id = enforce_mta_sts_policy(
        sender_domain=req.sender_domain,
        mta_sts_mode=req.mta_sts_mode,
    )

    thread_id = (
        req.reply_thread_id
        or compute_sha256_hex(f"{tenant}:{req.from_address}:{req.subject}")[
            :24
        ]
    )
    reply_to_token = generate_reply_to_token(
        tenant_id=tenant,
        thread_id=thread_id,
        sender_domain=req.sender_domain,
        secret=reply_secret,
    )
    inbound_reply_verified = False
    if req.inbound_reply_token is not None:
        inbound_reply_verified = verify_reply_to_token(
            req.inbound_reply_token,
            tenant_id=tenant,
            thread_id=thread_id,
            sender_domain=req.sender_domain,
            secret=reply_secret,
        )

    recipient_count = len(req.to_addresses)
    sla_met = req.measured_enqueue_ms < SLA_ENQUEUE_MS

    digest_material = {
        "feature_id": FEATURE_ID,
        "tenant_id": tenant,
        "actor_id": actor,
        "sender_domain": req.sender_domain,
        "body_sha256": body_sha256,
        "mta_sts_mode": req.mta_sts_mode,
        "mta_sts_policy_id": mta_sts_policy_id,
        "tls_required": tls_required,
        "recipient_count": recipient_count,
        "thread_id": thread_id,
    }
    digest_sha256 = compute_sha256_hex(canonical_json(digest_material))

    event_time = datetime.now(timezone.utc).isoformat()
    cloudevent = {
        "specversion": "1.0",
        "id": digest_sha256[:32],
        "source": f"urn:kestrel:tenant:{tenant}:comms:email",
        "type": EVENT_TYPE,
        "datacontenttype": "application/json",
        "time": event_time,
        "subject": f"email:{thread_id}",
        "data": {
            "feature_id": FEATURE_ID,
            "schema_version": SCHEMA_VERSION,
            "actor_id": actor,
            "sender_domain": req.sender_domain,
            "mta_sts_mode": req.mta_sts_mode,
            "mta_sts_policy_id": mta_sts_policy_id,
            "tls_required": tls_required,
            "recipient_count": recipient_count,
            "dkim_verified": dkim_verified,
            "inbound_reply_verified": inbound_reply_verified,
            "sla_met": sla_met,
            "measured_enqueue_ms": req.measured_enqueue_ms,
            "digest_sha256": digest_sha256,
        },
    }

    return {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "event_type": EVENT_TYPE,
        "tenant_id": tenant,
        "actor_id": actor,
        "dkim_header": dkim_header,
        "dkim_verified": dkim_verified,
        "body_sha256": body_sha256,
        "mta_sts_mode": req.mta_sts_mode,
        "mta_sts_policy_id": mta_sts_policy_id,
        "tls_required": tls_required,
        "reply_thread_id": thread_id,
        "reply_to_token": reply_to_token,
        "inbound_reply_verified": inbound_reply_verified,
        "recipient_count": recipient_count,
        "sla_met": sla_met,
        "measured_enqueue_ms": req.measured_enqueue_ms,
        "digest_sha256": digest_sha256,
        "cloudevent": cloudevent,
    }
