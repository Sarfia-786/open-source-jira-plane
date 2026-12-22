"""Schema and validation for R40-F26 branded email edge pipeline."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

FEATURE_ID = "R40-F26"
SCHEMA_VERSION = "contracts.download.rpc.v1"
EVENT_TYPE = "com.kestrel.r40.r25_branded_email_edge_inbound_reply_pipe.v1"
SLA_ENQUEUE_MS = 120.0
ALLOWED_MTA_STS_MODES = frozenset({"enforce", "testing", "none"})


@dataclass(frozen=True)
class BrandedEmailPayload:
    """Validated payload for R40-F26 branded email edge execution."""

    sender_domain: str
    from_address: str
    to_addresses: tuple[str, ...]
    subject: str
    body_text: str
    mta_sts_mode: str = "enforce"
    dkim_selector: str = "kestrel2026"
    reply_thread_id: str | None = None
    inbound_reply_token: str | None = None
    measured_enqueue_ms: float = 18.0


def validate_non_empty_str(value: Any, field_name: str) -> str:
    """Validate that value is a non-empty string after stripping."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return value.strip()


def validate_email_address(value: Any, field_name: str) -> str:
    """Validate that value is an email address string containing '@'."""
    addr = validate_non_empty_str(value, field_name)
    parts = addr.split("@")
    if len(parts) != 2 or not parts[0] or not parts[1]:
        raise ValueError(f"{field_name} must be a valid email address")
    return addr


def validate_branded_email_payload(
    payload: dict[str, Any],
) -> BrandedEmailPayload:
    """Validate an incoming R40-F26 payload dict."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dict")

    sender_domain = validate_non_empty_str(
        payload.get("sender_domain"),
        "sender_domain",
    )
    from_address = validate_email_address(
        payload.get("from_address"),
        "from_address",
    )

    raw_to = payload.get("to_addresses")
    if not isinstance(raw_to, list) or not raw_to:
        raise ValueError("to_addresses must be a non-empty list")
    to_addresses = tuple(
        validate_email_address(addr, "to_addresses[]") for addr in raw_to
    )

    subject = validate_non_empty_str(payload.get("subject"), "subject")

    body_text = payload.get("body_text")
    if not isinstance(body_text, str):
        raise ValueError("body_text must be a string")

    mta_sts_mode = payload.get("mta_sts_mode", "enforce")
    if (
        not isinstance(mta_sts_mode, str)
        or mta_sts_mode not in ALLOWED_MTA_STS_MODES
    ):
        raise ValueError(
            "mta_sts_mode must be one of 'enforce', 'testing', 'none'"
        )

    dkim_selector = validate_non_empty_str(
        payload.get("dkim_selector", "kestrel2026"),
        "dkim_selector",
    )

    raw_thread_id = payload.get("reply_thread_id")
    if raw_thread_id is None:
        reply_thread_id: str | None = None
    else:
        reply_thread_id = validate_non_empty_str(
            raw_thread_id,
            "reply_thread_id",
        )

    raw_reply_token = payload.get("inbound_reply_token")
    if raw_reply_token is None:
        inbound_reply_token: str | None = None
    elif not isinstance(raw_reply_token, str):
        raise ValueError("inbound_reply_token must be a string or None")
    else:
        inbound_reply_token = raw_reply_token.strip() or None

    raw_enqueue = payload.get("measured_enqueue_ms", 18.0)
    if (
        isinstance(raw_enqueue, bool)
        or not isinstance(raw_enqueue, (int, float))
        or float(raw_enqueue) < 0.0
    ):
        raise ValueError("measured_enqueue_ms must be a float >= 0")

    return BrandedEmailPayload(
        sender_domain=sender_domain,
        from_address=from_address,
        to_addresses=to_addresses,
        subject=subject,
        body_text=body_text,
        mta_sts_mode=mta_sts_mode,
        dkim_selector=dkim_selector,
        reply_thread_id=reply_thread_id,
        inbound_reply_token=inbound_reply_token,
        measured_enqueue_ms=float(raw_enqueue),
    )
