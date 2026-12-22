"""Schema and validation for R11 CRDT Collaborative Specs & Issues."""

from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

SCHEMA_VERSION = "internal.core.v1"
EVENT_TYPE = "com.kestrel.r40.r11_crdt_collaborative_specs_issues.v1"
ENDPOINT_PATH = (
    "/api/v2/open_source_jira_plane/r11-crdt-collaborative-specs-issues"
)
ENTITY_TABLE = "open_source_jira_plane_core_f04_state_f04"
MAX_BLOCKS = 256

_MAX_DOC_ID_LEN = 256
_MAX_TITLE_LEN = 512
_MAX_WEBHOOK_URL_LEN = 2048
_HOSTNAME_LABEL_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
_BLOCKED_HOSTNAMES = frozenset(
    {
        "localhost",
        "localhost.localdomain",
        "ip6-localhost",
        "ip6-loopback",
        "metadata.google.internal",
        "metadata",
    }
)
_BLOCKED_SUFFIXES = (
    ".localhost",
    ".local",
    ".internal",
    ".arpa",
)


class CRDTValidationError(ValueError):
    """Structured validation error for CRDT spec requests."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "CRDT_VALIDATION_ERROR",
        http_status: int = 400,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.http_status = http_status


@dataclass(frozen=True)
class CRDTBlockOp:
    """Single LWW-Element-Set CRDT operation on a document block."""

    block_id: str
    replica_id: str
    hlc_ts: int
    content: str
    deleted: bool = False


@dataclass(frozen=True)
class CRDTSpecRequest:
    """Validated request envelope for CRDT merge and span extraction."""

    schema_version: str
    doc_id: str
    title: str
    ops: tuple[CRDTBlockOp, ...]
    webhook_url: str | None = None


def _require_non_empty_str(
    value: Any,
    field_name: str,
    *,
    max_len: int | None = None,
) -> str:
    if not isinstance(value, str):
        raise CRDTValidationError(
            f"Field '{field_name}' must be a string.",
            code=f"INVALID_{field_name.upper()}",
        )
    stripped = value.strip()
    if not stripped:
        raise CRDTValidationError(
            f"Field '{field_name}' must be a non-empty string.",
            code=f"EMPTY_{field_name.upper()}",
        )
    if max_len is not None and len(stripped) > max_len:
        raise CRDTValidationError(
            f"Field '{field_name}' exceeds max length {max_len}.",
            code=f"TOO_LONG_{field_name.upper()}",
        )
    return stripped


def _is_disallowed_ip(
    addr: ipaddress.IPv4Address | ipaddress.IPv6Address,
) -> bool:
    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped:
        addr = addr.ipv4_mapped
    return (
        addr.is_private
        or addr.is_loopback
        or addr.is_link_local
        or addr.is_multicast
        or addr.is_reserved
        or addr.is_unspecified
        or not addr.is_global
    )


def _validate_webhook_url(raw_url: Any) -> str | None:
    if raw_url is None:
        return None
    if not isinstance(raw_url, str) or not raw_url.strip():
        raise CRDTValidationError(
            "Field 'webhook_url' must be a non-empty string when provided.",
            code="INVALID_WEBHOOK_URL",
        )
    url = raw_url.strip()
    if len(url) > _MAX_WEBHOOK_URL_LEN:
        raise CRDTValidationError(
            "Field 'webhook_url' exceeds maximum allowed length.",
            code="INVALID_WEBHOOK_URL",
        )
    parsed = urlparse(url)
    scheme = parsed.scheme.lower()
    if scheme not in ("http", "https"):
        raise CRDTValidationError(
            "Field 'webhook_url' must use http or https scheme.",
            code="UNSAFE_WEBHOOK_SCHEME",
        )
    if parsed.username is not None or parsed.password is not None:
        raise CRDTValidationError(
            "Field 'webhook_url' must not include embedded credentials.",
            code="UNSAFE_WEBHOOK_URL",
        )
    host = (parsed.hostname or "").strip().lower().rstrip(".")
    if not host:
        raise CRDTValidationError(
            "Field 'webhook_url' must include a valid hostname.",
            code="INVALID_WEBHOOK_HOST",
        )
    if host in _BLOCKED_HOSTNAMES or any(
        host.endswith(suffix) for suffix in _BLOCKED_SUFFIXES
    ):
        raise CRDTValidationError(
            "Field 'webhook_url' targets a blocked local or internal host.",
            code="SSRF_BLOCKED_HOST",
        )
    try:
        ip_obj = ipaddress.ip_address(host)
    except ValueError:
        ip_obj = None

    if ip_obj is not None:
        if _is_disallowed_ip(ip_obj):
            raise CRDTValidationError(
                "Field 'webhook_url' targets a non-public IP address.",
                code="SSRF_BLOCKED_IP",
            )
        return url

    # Reject integer/hex/octal encoded IP literals (e.g. 2130706433, 0x7f...)
    try:
        int(host, 0)
    except ValueError:
        pass
    else:
        raise CRDTValidationError(
            "Field 'webhook_url' uses a disallowed numeric host literal.",
            code="SSRF_BLOCKED_HOST",
        )

    labels = host.split(".")
    if len(labels) < 2:
        raise CRDTValidationError(
            "Field 'webhook_url' must use a fully qualified public domain.",
            code="SSRF_BLOCKED_HOST",
        )
    if all(label.isdigit() for label in labels):
        raise CRDTValidationError(
            "Field 'webhook_url' uses an ambiguous numeric host.",
            code="SSRF_BLOCKED_IP",
        )
    for label in labels:
        if not _HOSTNAME_LABEL_RE.match(label):
            raise CRDTValidationError(
                "Field 'webhook_url' contains an invalid hostname label.",
                code="INVALID_WEBHOOK_HOST",
            )
    return url


def _validate_op(raw_op: Any, index: int) -> CRDTBlockOp:
    if isinstance(raw_op, CRDTBlockOp):
        raw_dict: dict[str, Any] = {
            "block_id": raw_op.block_id,
            "replica_id": raw_op.replica_id,
            "hlc_ts": raw_op.hlc_ts,
            "content": raw_op.content,
            "deleted": raw_op.deleted,
        }
    elif isinstance(raw_op, dict):
        raw_dict = raw_op
    else:
        raise CRDTValidationError(
            f"Operation at index {index} must be an object.",
            code="INVALID_OP",
        )

    block_id = _require_non_empty_str(
        raw_dict.get("block_id"), f"ops[{index}].block_id", max_len=128
    )
    replica_id = _require_non_empty_str(
        raw_dict.get("replica_id"), f"ops[{index}].replica_id", max_len=128
    )
    hlc_ts = raw_dict.get("hlc_ts")
    if isinstance(hlc_ts, bool) or not isinstance(hlc_ts, int) or hlc_ts < 0:
        raise CRDTValidationError(
            f"Field 'ops[{index}].hlc_ts' must be a non-negative integer.",
            code="INVALID_HLC_TS",
        )
    content = raw_dict.get("content", "")
    if not isinstance(content, str):
        raise CRDTValidationError(
            f"Field 'ops[{index}].content' must be a string.",
            code="INVALID_CONTENT",
        )
    deleted = raw_dict.get("deleted", False)
    if not isinstance(deleted, bool):
        raise CRDTValidationError(
            f"Field 'ops[{index}].deleted' must be a boolean.",
            code="INVALID_DELETED_FLAG",
        )
    return CRDTBlockOp(
        block_id=block_id,
        replica_id=replica_id,
        hlc_ts=hlc_ts,
        content=content,
        deleted=deleted,
    )


def validate_crdt_payload(payload: dict[str, Any]) -> CRDTSpecRequest:
    """Validate and normalize a CRDT collaborative spec payload."""
    if not isinstance(payload, dict):
        raise CRDTValidationError(
            "Payload must be a JSON object.",
            code="INVALID_PAYLOAD",
        )

    schema_version = payload.get("schema_version")
    if schema_version != SCHEMA_VERSION:
        raise CRDTValidationError(
            f"Unsupported schema_version: expected '{SCHEMA_VERSION}'.",
            code="INVALID_SCHEMA_VERSION",
        )

    doc_id = _require_non_empty_str(
        payload.get("doc_id"), "doc_id", max_len=_MAX_DOC_ID_LEN
    )
    title = _require_non_empty_str(
        payload.get("title"), "title", max_len=_MAX_TITLE_LEN
    )

    raw_ops = payload.get("ops")
    if not isinstance(raw_ops, (list, tuple)):
        raise CRDTValidationError(
            "Field 'ops' must be a list of CRDT block operations.",
            code="INVALID_OPS",
        )
    if not (1 <= len(raw_ops) <= MAX_BLOCKS):
        raise CRDTValidationError(
            f"Field 'ops' must contain between 1 and {MAX_BLOCKS} items.",
            code="INVALID_OPS_LENGTH",
        )

    validated_ops = tuple(
        _validate_op(raw_op, idx) for idx, raw_op in enumerate(raw_ops)
    )
    webhook_url = _validate_webhook_url(payload.get("webhook_url"))

    return CRDTSpecRequest(
        schema_version=schema_version,
        doc_id=doc_id,
        title=title,
        ops=validated_ops,
        webhook_url=webhook_url,
    )
