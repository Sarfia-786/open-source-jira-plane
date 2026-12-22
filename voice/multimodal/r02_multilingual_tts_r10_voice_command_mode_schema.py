"""Schema and payload validation for R40-F29 TTS and voice commands."""

from __future__ import annotations

from typing import Any

FEATURE_ID = "R40-F29"
SCHEMA_VERSION = "contracts.audio.tts.http.v1"
EVENT_TYPE = "com.kestrel.r40.r02_multilingual_tts_r10_voice_command_mode.v1"
SLA_TTFA_MS = 220.0

SUPPORTED_LANGUAGES = frozenset(
    {"en", "es", "fr", "de", "hi", "ja", "ar", "pt", "zh"}
)
SUPPORTED_CODECS = frozenset({"pcm_16k", "opus_24k"})

DEFAULT_LANGUAGE = "en"
DEFAULT_CODEC = "opus_24k"
DEFAULT_VAD_FRAME_ENERGIES = [0.05, 0.72, 0.81, 0.65, 0.04]
DEFAULT_VAD_THRESHOLD = 0.35
DEFAULT_MEASURED_TTFA_MS = 88.0


def _require_non_empty_str(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return value.strip()


def _require_float(value: Any, field_name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field_name} must be a number")
    return float(value)


def _validate_vad_energies(raw: Any) -> list[float]:
    if not isinstance(raw, list):
        raise ValueError("vad_frame_energies must be a list of floats")
    result: list[float] = []
    for idx, val in enumerate(raw):
        energy = _require_float(val, f"vad_frame_energies[{idx}]")
        if energy < 0.0 or energy > 1.0:
            raise ValueError(
                f"vad_frame_energies[{idx}] must be in [0.0, 1.0]"
            )
        result.append(energy)
    return result


def validate_tts_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Validate and normalize an R40-F29 multilingual TTS payload."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dict")

    text = _require_non_empty_str(payload.get("text"), "text")

    language = payload.get("language", DEFAULT_LANGUAGE)
    if not isinstance(language, str) or language not in SUPPORTED_LANGUAGES:
        allowed = ", ".join(sorted(SUPPORTED_LANGUAGES))
        raise ValueError(f"language must be one of: {allowed}")

    codec = payload.get("codec", DEFAULT_CODEC)
    if not isinstance(codec, str) or codec not in SUPPORTED_CODECS:
        allowed = ", ".join(sorted(SUPPORTED_CODECS))
        raise ValueError(f"codec must be one of: {allowed}")

    raw_energies = payload.get(
        "vad_frame_energies", list(DEFAULT_VAD_FRAME_ENERGIES)
    )
    vad_frame_energies = _validate_vad_energies(raw_energies)

    raw_threshold = payload.get("vad_threshold", DEFAULT_VAD_THRESHOLD)
    vad_threshold = _require_float(raw_threshold, "vad_threshold")
    if vad_threshold <= 0.0 or vad_threshold >= 1.0:
        raise ValueError("vad_threshold must be strictly in (0.0, 1.0)")

    raw_command = payload.get("voice_command")
    if raw_command is None:
        voice_command: str | None = None
    elif isinstance(raw_command, str):
        voice_command = raw_command.strip() or None
    else:
        raise ValueError("voice_command must be a string or None")

    raw_ttfa = payload.get("measured_ttfa_ms", DEFAULT_MEASURED_TTFA_MS)
    measured_ttfa_ms = _require_float(raw_ttfa, "measured_ttfa_ms")
    if measured_ttfa_ms < 0.0:
        raise ValueError("measured_ttfa_ms must be >= 0")

    return {
        "text": text,
        "language": language,
        "codec": codec,
        "vad_frame_energies": vad_frame_energies,
        "vad_threshold": vad_threshold,
        "voice_command": voice_command,
        "measured_ttfa_ms": measured_ttfa_ms,
    }
