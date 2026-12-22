"""Multilingual TTS and voice command mode package (R40-F29)."""

from __future__ import annotations

from .r02_multilingual_tts_r10_voice_command_mode_adapter import (
    R02VoiceMultimodalAdapter,
    execute_r40_f29,
)
from .r02_multilingual_tts_r10_voice_command_mode_schema import (
    EVENT_TYPE,
    FEATURE_ID,
    SCHEMA_VERSION,
    SLA_TTFA_MS,
    SUPPORTED_CODECS,
    SUPPORTED_LANGUAGES,
    validate_tts_payload,
)

__all__ = [
    "EVENT_TYPE",
    "FEATURE_ID",
    "R02VoiceMultimodalAdapter",
    "SCHEMA_VERSION",
    "SLA_TTFA_MS",
    "SUPPORTED_CODECS",
    "SUPPORTED_LANGUAGES",
    "execute_r40_f29",
    "validate_tts_payload",
]
