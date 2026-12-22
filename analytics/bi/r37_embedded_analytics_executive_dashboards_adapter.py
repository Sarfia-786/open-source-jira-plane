"""Crypto and KPI aggregation adapter for R40-F23 embedded BI dashboards."""

from __future__ import annotations

import base64
import hashlib
import json
import time
from typing import Any

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

from analytics.bi.r37_embedded_analytics_executive_dashboards_schema import (
    WidgetMetric,
)

JWT_ALG = "RS256"

_KEY_CACHE: tuple[str, rsa.RSAPrivateKey, rsa.RSAPublicKey] | None = None


def _b64url_encode(data: bytes) -> str:
    """Encode bytes as unpadded base64url string."""
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _canonical_json(data: Any) -> bytes:
    """Serialize data deterministically to UTF-8 JSON bytes."""
    return json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("utf-8")


def get_rsa_keypair() -> tuple[str, rsa.RSAPrivateKey, rsa.RSAPublicKey]:
    """Return a cached module-level 2048-bit RSA keypair and key ID."""
    global _KEY_CACHE
    if _KEY_CACHE is None:
        private_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=2048,
        )
        public_key = private_key.public_key()
        spki_der = public_key.public_bytes(
            encoding=serialization.Encoding.DER,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        key_id = hashlib.sha256(spki_der).hexdigest()[:16]
        _KEY_CACHE = (key_id, private_key, public_key)
    return _KEY_CACHE


def mint_and_verify_embed_jwt(
    *,
    tenant_id: str,
    viewer_id: str,
    dashboard_id: str,
    ttl_seconds: int,
) -> tuple[str, str, bool]:
    """Mint a short-lived RS256 embed JWT and verify it with its public key."""
    key_id, private_key, public_key = get_rsa_keypair()
    now = int(time.time())
    header = {"alg": JWT_ALG, "typ": "JWT", "kid": key_id}
    claims = {
        "sub": viewer_id,
        "tid": tenant_id,
        "did": dashboard_id,
        "iat": now,
        "exp": now + ttl_seconds,
    }
    header_b64 = _b64url_encode(_canonical_json(header))
    claims_b64 = _b64url_encode(_canonical_json(claims))
    signing_input = f"{header_b64}.{claims_b64}".encode("ascii")

    signature = private_key.sign(
        signing_input,
        padding.PKCS1v15(),
        hashes.SHA256(),
    )
    public_key.verify(
        signature,
        signing_input,
        padding.PKCS1v15(),
        hashes.SHA256(),
    )
    token = f"{header_b64}.{claims_b64}.{_b64url_encode(signature)}"
    return token, JWT_ALG, True


def compute_kpi_rollup(widgets: tuple[WidgetMetric, ...]) -> dict[str, Any]:
    """Compute executive KPI rollup statistics and SHA-256 digest."""
    widget_count = len(widgets)
    metric_sum = round(sum(widget.value for widget in widgets), 6)
    metric_avg = round(metric_sum / widget_count, 6)
    canonical_widgets = [
        {
            "metric": widget.metric,
            "value": widget.value,
            "widget_id": widget.widget_id,
        }
        for widget in widgets
    ]
    kpi_digest_sha256 = hashlib.sha256(
        _canonical_json(canonical_widgets)
    ).hexdigest()
    return {
        "widget_count": widget_count,
        "metric_sum": metric_sum,
        "metric_avg": metric_avg,
        "kpi_digest_sha256": kpi_digest_sha256,
    }


def compute_payload_hash(payload: dict[str, Any]) -> str:
    """Compute SHA-256 hex digest over canonical payload JSON."""
    return hashlib.sha256(_canonical_json(payload)).hexdigest()
