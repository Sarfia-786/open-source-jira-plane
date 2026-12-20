"""Domain service for R40-F33 i18n, RTL, and regional compliance packs."""

from __future__ import annotations

import gzip
import hashlib
import json
import re
from datetime import datetime, timezone
from typing import Any

from ux.i18n.full_i18n_rtl_regional_compliance_pack_schema import (
    EVENT_TYPE,
    FEATURE_ID,
    SCHEMA_VERSION,
    SLA_BUNDLE_GZIP_BYTES,
    FullI18nRtlComplianceRequest,
)

ICU_PLACEHOLDER_PATTERN = re.compile(
    r"\{([A-Za-z_][A-Za-z0-9_]*)(?:,[^{}]*)?\}"
)


def extract_icu_placeholders(message: str) -> list[str]:
    """Extract sorted unique ICU placeholder names from a message string."""
    names = {
        match.group(1) for match in ICU_PLACEHOLDER_PATTERN.finditer(message)
    }
    return sorted(names)


def _canonical_json_bytes(data: dict[str, Any]) -> bytes:
    """Serialize a mapping to canonical UTF-8 JSON bytes."""
    return json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")


def _build_cloudevent(
    tenant_id: str,
    actor_id: str,
    locale: str,
    bundle_sha256: str,
    data: dict[str, Any],
) -> dict[str, Any]:
    """Construct a CloudEvents 1.0 envelope for the compiled pack."""
    event_id_seed = f"{FEATURE_ID}:{tenant_id}:{locale}:{bundle_sha256}"
    event_id = hashlib.sha256(event_id_seed.encode("utf-8")).hexdigest()[:32]
    timestamp = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    return {
        "specversion": "1.0",
        "id": event_id,
        "source": f"//kestrel/tenants/{tenant_id}/ux/i18n",
        "type": EVENT_TYPE,
        "subject": f"{FEATURE_ID}:{locale}",
        "time": timestamp,
        "datacontenttype": "application/json",
        "tenantid": tenant_id,
        "actorid": actor_id,
        "data": data,
    }


class FullI18nRtlComplianceService:
    """Compiles canonical i18n bundles with gzip SLA checks and SHA-256."""

    def compile_pack(
        self,
        tenant_id: str,
        actor_id: str,
        request: FullI18nRtlComplianceRequest,
    ) -> dict[str, Any]:
        """Compile, compress, hash, and wrap an i18n compliance bundle."""
        sorted_messages = dict(sorted(request.messages.items()))
        placeholders_by_key: dict[str, list[str]] = {}
        placeholder_count = 0
        for key, message in sorted_messages.items():
            names = extract_icu_placeholders(message)
            placeholders_by_key[key] = names
            placeholder_count += len(names)

        compliance_list = list(request.region_compliance)
        bundle = {
            "feature_id": FEATURE_ID,
            "schema_version": SCHEMA_VERSION,
            "locale": request.locale,
            "direction": request.direction,
            "region_compliance": compliance_list,
            "messages": sorted_messages,
            "placeholders": placeholders_by_key,
        }
        bundle_bytes = _canonical_json_bytes(bundle)
        bundle_sha256 = hashlib.sha256(bundle_bytes).hexdigest()
        compressed = gzip.compress(bundle_bytes, mtime=0)
        gzip_bytes = len(compressed)
        sla_met = gzip_bytes < SLA_BUNDLE_GZIP_BYTES

        summary_data = {
            "feature_id": FEATURE_ID,
            "schema_version": SCHEMA_VERSION,
            "locale": request.locale,
            "direction": request.direction,
            "message_count": len(sorted_messages),
            "icu_placeholder_count": placeholder_count,
            "region_compliance": compliance_list,
            "gzip_bytes": gzip_bytes,
            "sla_met": sla_met,
            "bundle_sha256": bundle_sha256,
        }
        cloudevent = _build_cloudevent(
            tenant_id=tenant_id,
            actor_id=actor_id,
            locale=request.locale,
            bundle_sha256=bundle_sha256,
            data=summary_data,
        )

        return {
            "feature_id": FEATURE_ID,
            "schema_version": SCHEMA_VERSION,
            "event_type": EVENT_TYPE,
            "locale": request.locale,
            "direction": request.direction,
            "message_count": len(sorted_messages),
            "icu_placeholder_count": placeholder_count,
            "region_compliance": compliance_list,
            "gzip_bytes": gzip_bytes,
            "sla_met": sla_met,
            "bundle_sha256": bundle_sha256,
            "cloudevent": cloudevent,
        }
