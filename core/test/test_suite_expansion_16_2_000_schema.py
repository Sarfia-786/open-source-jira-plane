"""R40-F01 Test Suite Expansion (16 -> 2,000+) schema & validator."""

from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass, field
from typing import Any, Optional
from urllib.parse import urlparse

SCHEMA_VERSION = "internal.core.v1"
EVENT_TYPE = "com.kestrel.r40.test_suite_expansion_16_2_000.v1"
ENDPOINT_PATH = "/api/v2/open_source_jira_plane/test-suite-expansion-16-2-000"
ENTITY_TABLE = "open_source_jira_plane_core_f01_state_f01"
MAX_DAG_NODES = 256
MAX_DAG_DEPTH = 32
MAX_PAYLOAD_BYTES = 131072

NODE_ID_RE = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")


class F01ValidationError(ValueError):
    def __init__(self, message: str, code: str = "R40_F01_SCHEMA_INVALID"):
        super().__init__(message)
        self.code = code
        self.http_status = 400


@dataclass(frozen=True)
class ExecutionNode:
    node_id: str
    kind: str
    depends_on: tuple[str, ...] = ()
    target_url: Optional[str] = None
    params: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "node_id": self.node_id,
            "kind": self.kind,
            "depends_on": list(self.depends_on),
            "target_url": self.target_url,
            "params": dict(self.params),
        }


@dataclass(frozen=True)
class TestSuiteExpansionRequest:
    schema_version: str
    suite_name: str
    nodes: tuple[ExecutionNode, ...]
    target_test_count: int = 2000
    metadata: dict[str, Any] = field(default_factory=dict)


def validate_ssrf_safe_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise F01ValidationError(f"Unsupported URL scheme: {parsed.scheme}")
    if parsed.username or parsed.password:
        raise F01ValidationError("Credentials in URL are forbidden.")
    host = (parsed.hostname or "").strip().lower()
    if not host or host in ("localhost", "localhost.localdomain"):
        raise F01ValidationError("Loopback host is forbidden.")
    try:
        ip = ipaddress.ip_address(host)
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_reserved
            or ip.is_multicast
            or ip.is_unspecified
        ):
            raise F01ValidationError("Private or reserved IP is forbidden.")
    except ValueError:
        pass
    return url


def validate_f01_payload(payload: dict[str, Any]) -> TestSuiteExpansionRequest:
    if not isinstance(payload, dict):
        raise F01ValidationError("Payload must be a JSON object.")
    schema_version = payload.get("schema_version")
    if schema_version != SCHEMA_VERSION:
        raise F01ValidationError(f"schema_version must be '{SCHEMA_VERSION}'.")
    suite_name = str(payload.get("suite_name") or "").strip()
    if not suite_name or len(suite_name) > 128:
        raise F01ValidationError("suite_name must be 1..128 characters.")
    target_count = payload.get("target_test_count", 2000)
    if (
        isinstance(target_count, bool)
        or not isinstance(target_count, int)
        or target_count < 1
        or target_count > 100000
    ):
        raise F01ValidationError("target_test_count must be int in 1..100000.")
    raw_nodes = payload.get("nodes")
    if not isinstance(raw_nodes, list) or not (
        1 <= len(raw_nodes) <= MAX_DAG_NODES
    ):
        raise F01ValidationError(
            f"nodes must be a list of 1..{MAX_DAG_NODES} items."
        )
    nodes: list[ExecutionNode] = []
    for item in raw_nodes:
        if not isinstance(item, dict):
            raise F01ValidationError("Each node must be an object.")
        nid = str(item.get("node_id") or "").strip()
        if not NODE_ID_RE.match(nid):
            raise F01ValidationError(f"Invalid node_id: {nid!r}")
        kind = str(item.get("kind") or "unit").strip()
        deps_raw = item.get("depends_on") or []
        if not isinstance(deps_raw, list):
            raise F01ValidationError("depends_on must be a list.")
        t_url = item.get("target_url")
        if t_url is not None:
            t_url = validate_ssrf_safe_url(str(t_url))
        params = item.get("params") or {}
        if not isinstance(params, dict):
            raise F01ValidationError("params must be an object.")
        nodes.append(
            ExecutionNode(
                node_id=nid,
                kind=kind,
                depends_on=tuple(str(d).strip() for d in deps_raw),
                target_url=t_url,
                params=params,
            )
        )
    meta = payload.get("metadata") or {}
    if not isinstance(meta, dict):
        raise F01ValidationError("metadata must be an object.")
    return TestSuiteExpansionRequest(
        schema_version=SCHEMA_VERSION,
        suite_name=suite_name,
        nodes=tuple(nodes),
        target_test_count=target_count,
        metadata=meta,
    )
