"""Domain service for R40-F46 meeting-to-action-item extraction."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from typing import Any

from ai.meeting_extractor.meeting_extractor_schema import (
    EVENT_TYPE,
    FEATURE_ID,
    SCHEMA_VERSION,
    MeetingExtractorRequest,
    TranscriptSegment,
)

ACTION_VERB_PATTERN = re.compile(
    r"\b("
    r"will|need to|needs to|must|should|action item|todo|follow up|"
    r"assign|schedule|send|review|update|prepare|create|fix|ship|"
    r"deploy|document|investigate|share|draft|finalize|confirm"
    r")\b",
    re.IGNORECASE,
)

URGENT_PATTERN = re.compile(
    r"\b(urgent|asap|immediately|blocker|critical|eod|today|p0|p1)\b",
    re.IGNORECASE,
)

HIGH_PATTERN = re.compile(
    r"\b(important|priority|tomorrow|this week|soon|deadline|p2)\b",
    re.IGNORECASE,
)

OWNER_PREFIX_PATTERN = re.compile(
    r"\bowner\s*:\s*([A-Za-z0-9_.@-]+)",
    re.IGNORECASE,
)

OWNER_ASSIGN_PATTERN = re.compile(
    r"\b([A-Z][a-z]+)\s+(?:will|needs? to|must|should)\b",
)


def _canonical_sha256(data: Any) -> str:
    encoded = json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _detect_priority(text: str) -> str:
    if URGENT_PATTERN.search(text):
        return "high"
    if HIGH_PATTERN.search(text):
        return "medium"
    return "low"


def _detect_owner(segment: TranscriptSegment) -> str:
    explicit = OWNER_PREFIX_PATTERN.search(segment.text)
    if explicit:
        return explicit.group(1)
    assigned = OWNER_ASSIGN_PATTERN.search(segment.text)
    if assigned:
        return assigned.group(1)
    return segment.speaker


def _extract_items_from_segments(
    meeting_id: str,
    segments: tuple[TranscriptSegment, ...],
) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for index, segment in enumerate(segments):
        match = ACTION_VERB_PATTERN.search(segment.text)
        if not match:
            continue
        owner = _detect_owner(segment)
        priority = _detect_priority(segment.text)
        item_seed = (
            f"{meeting_id}:{index}:{segment.timestamp_sec}:"
            f"{owner}:{match.group(1).lower()}"
        )
        item_id = hashlib.sha256(item_seed.encode("utf-8")).hexdigest()[:16]
        items.append(
            {
                "item_id": f"act-{item_id}",
                "title": segment.text[:120],
                "owner": owner,
                "priority": priority,
                "action_verb": match.group(1).lower(),
                "source_speaker": segment.speaker,
                "timestamp_sec": segment.timestamp_sec,
                "status": "pending_human_confirmation",
            }
        )
    return items


def _build_cloudevent(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    event_data: dict[str, Any],
    digest_sha256: str,
) -> dict[str, Any]:
    event_id_seed = f"{FEATURE_ID}:{tenant_id}:{idempotency_key}"
    event_id = hashlib.sha256(event_id_seed.encode("utf-8")).hexdigest()[:32]
    return {
        "specversion": "1.0",
        "id": event_id,
        "source": f"urn:kestrel:tenant:{tenant_id}:meeting-extractor",
        "type": EVENT_TYPE,
        "time": datetime.now(timezone.utc).isoformat(),
        "datacontenttype": "application/json",
        "subject": event_data["meeting_id"],
        "tenantid": tenant_id,
        "actorid": actor_id,
        "idempotencykey": idempotency_key,
        "digestsha256": digest_sha256,
        "data": event_data,
    }


def extract_action_items(
    tenant_id: str,
    actor_id: str,
    idempotency_key: str,
    request: MeetingExtractorRequest,
) -> dict[str, Any]:
    """Extract action items while discarding raw ephemeral transcript."""
    ephemeral_buffer = [
        {
            "speaker": seg.speaker,
            "text": seg.text,
            "timestamp_sec": seg.timestamp_sec,
        }
        for seg in request.transcript_segments
    ]
    transcript_sha256 = _canonical_sha256(ephemeral_buffer)

    action_items = _extract_items_from_segments(
        meeting_id=request.meeting_id,
        segments=request.transcript_segments,
    )

    ephemeral_buffer.clear()

    domain_output: dict[str, Any] = {
        "meeting_id": request.meeting_id,
        "transcript_sha256": transcript_sha256,
        "human_confirm_inbox": True,
        "ephemeral_buffer_cleared": True,
        "auto_create_without_confirm": False,
        "action_item_count": len(action_items),
        "action_items": action_items,
    }

    digest_payload = {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "tenant_id": tenant_id,
        "actor_id": actor_id,
        "idempotency_key": idempotency_key,
        "domain_output": domain_output,
    }
    digest_sha256 = _canonical_sha256(digest_payload)

    cloudevent = _build_cloudevent(
        tenant_id=tenant_id,
        actor_id=actor_id,
        idempotency_key=idempotency_key,
        event_data=domain_output,
        digest_sha256=digest_sha256,
    )

    return {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "event_type": EVENT_TYPE,
        "cloudevent": cloudevent,
        "digest_sha256": digest_sha256,
        **domain_output,
    }
