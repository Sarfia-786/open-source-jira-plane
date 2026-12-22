"""Domain service for R40-F29 multilingual TTS and voice command mode."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from typing import Any

from .r02_multilingual_tts_r10_voice_command_mode_schema import (
    EVENT_TYPE,
    FEATURE_ID,
    SCHEMA_VERSION,
    SLA_TTFA_MS,
    validate_tts_payload,
)

_MAX_WORDS_PER_CHUNK = 8
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?।。！？])\s+")
_MS_PER_WORD_BY_CODEC = {
    "pcm_16k": 310.0,
    "opus_24k": 280.0,
}

_INTENT_PATTERNS: list[tuple[str, re.Pattern[str], float]] = [
    (
        "create_issue",
        re.compile(
            r"\b(create|open|file|add|new)\b.*\b(issue|bug|ticket|task)\b",
            re.IGNORECASE,
        ),
        0.92,
    ),
    (
        "assign_sprint",
        re.compile(
            r"\b(assign|move|schedule|add)\b.*\b(sprint|iteration)\b",
            re.IGNORECASE,
        ),
        0.90,
    ),
    (
        "summarize_cycle",
        re.compile(
            r"\b(summarize|summary|recap|overview)\b.*\b(cycle|sprint|week)\b",
            re.IGNORECASE,
        ),
        0.89,
    ),
    (
        "search_backlog",
        re.compile(
            r"\b(search|find|list|show|filter)\b.*\b(backlog|issues|tasks)\b",
            re.IGNORECASE,
        ),
        0.88,
    ),
]


def _sha256_canonical(obj: Any) -> str:
    serialized = json.dumps(
        obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True
    )
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def run_vad_endpointing(
    frame_energies: list[float],
    threshold: float,
) -> tuple[list[dict[str, Any]], float, bool]:
    """Run deterministic Silero-style energy VAD endpointing."""
    if not frame_energies:
        return [], 0.0, False

    segments: list[dict[str, Any]] = []
    active_count = 0
    in_speech = False
    start_idx = 0
    bucket: list[float] = []

    for idx, energy in enumerate(frame_energies):
        if energy >= threshold:
            active_count += 1
            if not in_speech:
                in_speech = True
                start_idx = idx
                bucket = [energy]
            else:
                bucket.append(energy)
        elif in_speech:
            segments.append(
                {
                    "start_frame": start_idx,
                    "end_frame": idx - 1,
                    "peak_energy": round(max(bucket), 6),
                    "mean_energy": round(sum(bucket) / len(bucket), 6),
                }
            )
            in_speech = False
            bucket = []

    if in_speech and bucket:
        segments.append(
            {
                "start_frame": start_idx,
                "end_frame": len(frame_energies) - 1,
                "peak_energy": round(max(bucket), 6),
                "mean_energy": round(sum(bucket) / len(bucket), 6),
            }
        )

    speech_ratio = round(active_count / len(frame_energies), 6)
    endpoint_detected = bool(segments and frame_energies[-1] < threshold)
    return segments, speech_ratio, endpoint_detected


def chunk_text_for_streaming(
    text: str,
    codec: str,
    language: str,
) -> list[dict[str, Any]]:
    """Split text into deterministic streaming TTS audio chunk metadata."""
    raw_sentences = [
        part.strip()
        for part in _SENTENCE_SPLIT_RE.split(text.strip())
        if part.strip()
    ]
    segments: list[str] = []
    for sentence in raw_sentences:
        words = sentence.split()
        if len(words) <= _MAX_WORDS_PER_CHUNK:
            segments.append(sentence)
        else:
            for i in range(0, len(words), _MAX_WORDS_PER_CHUNK):
                segments.append(" ".join(words[i : i + _MAX_WORDS_PER_CHUNK]))

    ms_per_word = _MS_PER_WORD_BY_CODEC[codec]
    chunks: list[dict[str, Any]] = []
    for idx, seg in enumerate(segments):
        word_count = max(1, len(seg.split()))
        estimated_ms = round(word_count * ms_per_word, 2)
        chunk_sha256 = _sha256_canonical(
            {
                "chunk_index": idx,
                "language": language,
                "codec": codec,
                "text_segment": seg,
                "estimated_ms": estimated_ms,
            }
        )
        chunks.append(
            {
                "chunk_index": idx,
                "text_segment": seg,
                "codec": codec,
                "estimated_ms": estimated_ms,
                "chunk_sha256": chunk_sha256,
            }
        )
    return chunks


def parse_voice_command(voice_command: str | None) -> dict[str, Any]:
    """Parse an optional voice command into a structured intent payload."""
    if not voice_command:
        return {
            "intent": "freeform_narration",
            "confidence": 1.0,
            "raw_command": None,
            "slots": {},
        }

    for intent_name, pattern, confidence in _INTENT_PATTERNS:
        if pattern.search(voice_command):
            return {
                "intent": intent_name,
                "confidence": confidence,
                "raw_command": voice_command,
                "slots": {"query_text": voice_command},
            }

    return {
        "intent": "freeform_narration",
        "confidence": 0.75,
        "raw_command": voice_command,
        "slots": {"query_text": voice_command},
    }


def _build_cloudevent(
    tenant_id: str,
    actor_id: str,
    manifest_sha256: str,
    data: dict[str, Any],
) -> dict[str, Any]:
    event_id_src = f"{FEATURE_ID}:{tenant_id}:{actor_id}:{manifest_sha256}"
    event_id = hashlib.sha256(event_id_src.encode("utf-8")).hexdigest()[:32]
    timestamp = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    return {
        "specversion": "1.0",
        "id": event_id,
        "source": f"//kestrel/tenants/{tenant_id}/voice/multimodal",
        "type": EVENT_TYPE,
        "subject": f"{FEATURE_ID}:{actor_id}",
        "time": timestamp,
        "datacontenttype": "application/json",
        "dataschema": SCHEMA_VERSION,
        "data": data,
    }


def synthesize_voice_stream(
    tenant_id: str,
    actor_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Execute VAD endpointing, chunking, intent parsing, and manifest."""
    if not isinstance(tenant_id, str) or not tenant_id.strip():
        raise ValueError("tenant_id must be a non-empty string")
    if not isinstance(actor_id, str) or not actor_id.strip():
        raise ValueError("actor_id must be a non-empty string")

    validated = validate_tts_payload(payload)
    text = validated["text"]
    language = validated["language"]
    codec = validated["codec"]
    vad_frame_energies = validated["vad_frame_energies"]
    vad_threshold = validated["vad_threshold"]
    voice_command = validated["voice_command"]
    measured_ttfa_ms = validated["measured_ttfa_ms"]

    speech_segments, speech_ratio, endpoint_detected = run_vad_endpointing(
        vad_frame_energies, vad_threshold
    )
    chunks = chunk_text_for_streaming(text, codec, language)
    parsed_intent = parse_voice_command(voice_command)

    manifest_sha256 = _sha256_canonical(
        {
            "feature_id": FEATURE_ID,
            "language": language,
            "codec": codec,
            "speech_segments": speech_segments,
            "chunks": chunks,
            "parsed_intent": parsed_intent,
        }
    )
    sla_met = measured_ttfa_ms < SLA_TTFA_MS

    ce_data = {
        "feature_id": FEATURE_ID,
        "language": language,
        "codec": codec,
        "chunk_count": len(chunks),
        "endpoint_detected": endpoint_detected,
        "intent": parsed_intent["intent"],
        "manifest_sha256": manifest_sha256,
        "sla_met": sla_met,
    }
    cloudevent = _build_cloudevent(
        tenant_id.strip(), actor_id.strip(), manifest_sha256, ce_data
    )

    return {
        "feature_id": FEATURE_ID,
        "schema_version": SCHEMA_VERSION,
        "event_type": EVENT_TYPE,
        "tenant_id": tenant_id.strip(),
        "actor_id": actor_id.strip(),
        "language": language,
        "codec": codec,
        "speech_segments": speech_segments,
        "speech_ratio": speech_ratio,
        "endpoint_detected": endpoint_detected,
        "chunks": chunks,
        "chunk_count": len(chunks),
        "parsed_intent": parsed_intent,
        "manifest_sha256": manifest_sha256,
        "sla_met": sla_met,
        "measured_ttfa_ms": measured_ttfa_ms,
        "cloudevent": cloudevent,
    }
