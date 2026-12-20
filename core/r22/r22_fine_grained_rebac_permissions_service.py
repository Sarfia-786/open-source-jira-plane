"""ReBAC graph evaluation engine and service entrypoint for R40-F02."""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict, deque
from collections.abc import Sequence
from typing import Any

from core.r22.r22_fine_grained_rebac_permissions_adapter import (
    ReBACBackpressurePipeline,
)
from core.r22.r22_fine_grained_rebac_permissions_schema import (
    EVENT_TYPE,
    FEATURE_ID,
    SCHEMA_VERSION,
    PermissionCheck,
    ReBACValidationError,
    RelationTuple,
    compute_payload_hash,
    compute_zed_token,
    validate_rebac_payload,
)

ROLE_HIERARCHY_RANK: dict[str, int] = {
    "viewer": 1,
    "member": 2,
    "editor": 3,
    "admin": 4,
    "owner": 5,
}

_DEFAULT_PIPELINE = ReBACBackpressurePipeline()


class ReBACPermissionEngine:
    """Fine-grained ReBAC permission evaluator supporting:
    - Direct grants on target objects
    - Role inheritance (owner -> admin -> editor -> member -> viewer)
    - Transitive parent object hierarchy with cycle detection
    - Subject-set / group membership indirection with cycle detection
    """

    def __init__(self, tuples: Sequence[RelationTuple]) -> None:
        self._tuples: tuple[RelationTuple, ...] = tuple(tuples)
        self._grants: dict[tuple[str, str], list[RelationTuple]] = defaultdict(
            list
        )
        self._parents: dict[tuple[str, str], list[tuple[str, str]]] = (
            defaultdict(list)
        )
        self._build_indexes()
        self._graph_digest = self._compute_graph_digest()

    @property
    def graph_digest(self) -> str:
        """Canonical SHA-256 digest of the indexed relation graph."""
        return self._graph_digest

    def _build_indexes(self) -> None:
        sorted_tuples = sorted(
            self._tuples,
            key=lambda t: (
                t.object_type,
                t.object_id,
                t.relation,
                t.subject_type,
                t.subject_id,
            ),
        )
        for item in sorted_tuples:
            obj_key = (item.object_type, item.object_id)
            if item.relation == "parent":
                parent_key = (item.subject_type, item.subject_id)
                if parent_key not in self._parents[obj_key]:
                    self._parents[obj_key].append(parent_key)
            else:
                self._grants[obj_key].append(item)

        for obj_key in self._grants:
            self._grants[obj_key].sort(
                key=lambda t: (
                    -ROLE_HIERARCHY_RANK.get(t.relation, 0),
                    t.subject_type,
                    t.subject_id,
                )
            )

    def _compute_graph_digest(self) -> str:
        canonical = sorted(
            (
                t.object_type,
                t.object_id,
                t.relation,
                t.subject_type,
                t.subject_id,
            )
            for t in self._tuples
        )
        raw = json.dumps(canonical, separators=(",", ":")).encode("utf-8")
        return hashlib.sha256(raw).hexdigest()

    def _find_subject_membership_path(
        self,
        group_key: tuple[str, str],
        subject_id: str,
    ) -> list[str] | None:
        """BFS over subject-set memberships with strict cycle detection."""
        visited: set[tuple[str, str]] = {group_key}
        queue: deque[tuple[tuple[str, str], list[str]]] = deque(
            [(group_key, [])]
        )

        while queue:
            curr_key, path = queue.popleft()
            for grant in self._grants.get(curr_key, ()):
                if grant.relation not in ROLE_HIERARCHY_RANK:
                    continue
                edge = (
                    f"{grant.object_type}:{grant.object_id}"
                    f"#{grant.relation}"
                    f"@{grant.subject_type}:{grant.subject_id}"
                )
                if grant.subject_id == subject_id:
                    return [*path, edge]
                next_key = (grant.subject_type, grant.subject_id)
                if next_key not in visited and next_key in self._grants:
                    visited.add(next_key)
                    queue.append((next_key, [*path, edge]))
        return None

    def evaluate_check(self, check: PermissionCheck) -> dict[str, Any]:
        """Evaluate a single PermissionCheck deterministically."""
        required_rank = ROLE_HIERARCHY_RANK.get(check.permission)
        if required_rank is None:
            return {
                "object_type": check.object_type,
                "object_id": check.object_id,
                "permission": check.permission,
                "subject_id": check.subject_id,
                "allowed": False,
                "matched_path": [],
            }

        start_key = (check.object_type, check.object_id)
        visited_objects: set[tuple[str, str]] = {start_key}
        queue: deque[tuple[tuple[str, str], list[str]]] = deque(
            [(start_key, [])]
        )

        while queue:
            curr_key, object_path = queue.popleft()
            grants = self._grants.get(curr_key, ())

            # 1. Direct grant + role inheritance check
            for grant in grants:
                grant_rank = ROLE_HIERARCHY_RANK.get(grant.relation, 0)
                if (
                    grant.subject_id == check.subject_id
                    and grant_rank >= required_rank
                ):
                    grant_edge = (
                        f"{grant.object_type}:{grant.object_id}"
                        f"#{grant.relation}"
                        f"@{grant.subject_type}:{grant.subject_id}"
                    )
                    matched_path = [*object_path, grant_edge]
                    if grant.relation != check.permission:
                        matched_path.append(
                            f"role:{grant.relation}->{check.permission}"
                        )
                    return {
                        "object_type": check.object_type,
                        "object_id": check.object_id,
                        "permission": check.permission,
                        "subject_id": check.subject_id,
                        "allowed": True,
                        "matched_path": matched_path,
                    }

            # 2. Subject-set / group membership indirection
            for grant in grants:
                grant_rank = ROLE_HIERARCHY_RANK.get(grant.relation, 0)
                if grant_rank < required_rank:
                    continue
                subject_node = (grant.subject_type, grant.subject_id)
                if subject_node not in self._grants:
                    continue
                member_path = self._find_subject_membership_path(
                    subject_node,
                    check.subject_id,
                )
                if member_path is not None:
                    grant_edge = (
                        f"{grant.object_type}:{grant.object_id}"
                        f"#{grant.relation}"
                        f"@{grant.subject_type}:{grant.subject_id}"
                    )
                    matched_path = [
                        *object_path,
                        grant_edge,
                        *member_path,
                    ]
                    if grant.relation != check.permission:
                        matched_path.append(
                            f"role:{grant.relation}->{check.permission}"
                        )
                    return {
                        "object_type": check.object_type,
                        "object_id": check.object_id,
                        "permission": check.permission,
                        "subject_id": check.subject_id,
                        "allowed": True,
                        "matched_path": matched_path,
                    }

            # 3. Transitive parent object hierarchy with cycle detection
            for parent_key in self._parents.get(curr_key, ()):
                if parent_key in visited_objects:
                    continue
                visited_objects.add(parent_key)
                parent_edge = (
                    f"{curr_key[0]}:{curr_key[1]}#parent->"
                    f"{parent_key[0]}:{parent_key[1]}"
                )
                queue.append((parent_key, [*object_path, parent_edge]))

        return {
            "object_type": check.object_type,
            "object_id": check.object_id,
            "permission": check.permission,
            "subject_id": check.subject_id,
            "allowed": False,
            "matched_path": [],
        }


def compute_audit_checksum(
    tenant_id: str,
    idempotency_key: str,
    namespace: str,
    payload_hash: str,
    zed_token: str,
    result_digest: str,
    version: int,
) -> str:
    """Compute chained SHA-256 audit checksum across inputs and decisions."""
    chain = (
        f"{SCHEMA_VERSION}|{EVENT_TYPE}|{FEATURE_ID}|"
        f"{tenant_id}|{idempotency_key}|{namespace}|"
        f"{payload_hash}|{zed_token}|{result_digest}|{version}"
    ).encode("utf-8")
    return hashlib.sha256(chain).hexdigest()


def invalidate_tenant_rebac_cache(
    tenant_id: str,
    pipeline: ReBACBackpressurePipeline | None = None,
) -> int:
    """Fail-closed invalidation helper for tenant ReBAC read-cache."""
    active_pipeline = pipeline if pipeline is not None else _DEFAULT_PIPELINE
    return active_pipeline.invalidate_on_write(tenant_id)


def execute_rebac_evaluation(
    tenant_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
    version: int = 1,
    pipeline: ReBACBackpressurePipeline | None = None,
) -> dict[str, Any]:
    """Validate payload, evaluate ReBAC checks, and return signed result."""
    if not isinstance(tenant_id, str) or not tenant_id.strip():
        raise ReBACValidationError(
            "Field 'tenant_id' must be a non-empty string.",
            code="INVALID_TENANT_ID",
            http_status=400,
        )
    if not isinstance(idempotency_key, str) or not idempotency_key.strip():
        raise ReBACValidationError(
            "Field 'idempotency_key' must be a non-empty string.",
            code="INVALID_IDEMPOTENCY_KEY",
            http_status=400,
        )
    if (
        isinstance(version, bool)
        or not isinstance(version, int)
        or version < 1
    ):
        raise ReBACValidationError(
            "Field 'version' must be a positive integer.",
            code="INVALID_VERSION",
            http_status=400,
        )

    clean_tenant = tenant_id.strip()
    clean_idem = idempotency_key.strip()
    request = validate_rebac_payload(payload)
    payload_hash = compute_payload_hash(request)
    zed_token = compute_zed_token(clean_tenant, payload_hash, version)

    engine = ReBACPermissionEngine(request.tuples)
    active_pipeline = pipeline if pipeline is not None else _DEFAULT_PIPELINE
    batch_result = active_pipeline.process_checks(
        tenant_id=clean_tenant,
        namespace=request.namespace,
        graph_digest=engine.graph_digest,
        checks=request.checks,
        evaluator=engine.evaluate_check,
        batch_limit=request.batch_limit,
    )

    decisions = list(batch_result.decisions)
    total_checks = len(decisions)
    allowed_count = sum(1 for item in decisions if item["allowed"])
    denied_count = total_checks - allowed_count

    audit_checksum = compute_audit_checksum(
        tenant_id=clean_tenant,
        idempotency_key=clean_idem,
        namespace=request.namespace,
        payload_hash=payload_hash,
        zed_token=zed_token,
        result_digest=batch_result.result_digest,
        version=version,
    )

    return {
        "schema_version": SCHEMA_VERSION,
        "feature_id": FEATURE_ID,
        "namespace": request.namespace,
        "zed_token": zed_token,
        "decisions": decisions,
        "summary": {
            "total_checks": total_checks,
            "allowed_count": allowed_count,
            "denied_count": denied_count,
            "cache_hit_ratio": batch_result.cache_hit_ratio,
        },
        "payload_hash": payload_hash,
        "audit_checksum": audit_checksum,
        "event_type": EVENT_TYPE,
    }
