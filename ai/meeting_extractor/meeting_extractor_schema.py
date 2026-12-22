"""Domain schema and validation for R40-F46 meeting action extractor."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

FEATURE_ID = "R40-F46"
SCHEMA_VERSION = "internal.core.v1"
EVENT_TYPE = "com.kestrel.r40.meeting_to_action_item_issue_extractor.v1"


@dataclass(frozen=True)
class TranscriptSegment:
    """Single validated speaker utterance from a meeting transcript."""

    speaker: str
    text: str
    timestamp_sec: float


@dataclass(frozen=True)
class MeetingExtractorRequest:
    """Validated input contract for R40-F46 action item extraction."""

    meeting_id: str
    transcript_segments: tuple[TranscriptSegment, ...]
    auto_create_without_confirm: bool
    schema_version: str


def _require_non_empty_str(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return value.strip()


def _parse_segment(raw: Any, index: int) -> TranscriptSegment:
    if not isinstance(raw, dict):
        raise ValueError(f"transcript_segments[{index}] must be a dict")
    speaker = _require_non_empty_str(
        raw.get("speaker"),
        f"transcript_segments[{index}].speaker",
    )
    text = _require_non_empty_str(
        raw.get("text"),
        f"transcript_segments[{index}].text",
    )
    ts = raw.get("timestamp_sec")
    if isinstance(ts, bool) or not isinstance(ts, (int, float)) or ts < 0:
        msg = (
            f"transcript_segments[{index}].timestamp_sec must be a "
            "non-negative number"
        )
        raise ValueError(msg)
    return TranscriptSegment(
        speaker=speaker,
        text=text,
        timestamp_sec=float(ts),
    )


def validate_meeting_extractor_payload(
    payload: Any,
) -> MeetingExtractorRequest:
    """Validate and normalize an R40-F46 payload dict."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dict")

    schema_version = payload.get("schema_version")
    if schema_version != SCHEMA_VERSION:
        raise ValueError(f"schema_version must be '{SCHEMA_VERSION}'")

    meeting_id = _require_non_empty_str(
        payload.get("meeting_id"),
        "meeting_id",
    )

    auto_create = payload.get("auto_create_without_confirm", False)
    if not isinstance(auto_create, bool):
        raise ValueError("auto_create_without_confirm must be a boolean")
    if auto_create:
        msg = (
            "auto_create_without_confirm must be False; "
            "human-confirm inbox only"
        )
        raise ValueError(msg)

    raw_segments = payload.get("transcript_segments")
    if not isinstance(raw_segments, list):
        raise ValueError("transcript_segments must be a list")

    segments = tuple(
        _parse_segment(seg, idx) for idx, seg in enumerate(raw_segments)
    )

    return MeetingExtractorRequest(
        meeting_id=meeting_id,
        transcript_segments=segments,
        auto_create_without_confirm=False,
        schema_version=schema_version,
    )
