"""Adapter entrypoint for R40-F29 multilingual TTS and voice commands."""

from __future__ import annotations

from typing import Any

from .r02_multilingual_tts_r10_voice_command_mode_schema import (
    EVENT_TYPE,
    FEATURE_ID,
    SCHEMA_VERSION,
    SLA_TTFA_MS,
)
from .r02_multilingual_tts_r10_voice_command_mode_service import (
    synthesize_voice_stream,
)


class R02VoiceMultimodalAdapter:
    """Adapter wrapping the R40-F29 multilingual TTS and voice service."""

    feature_id = FEATURE_ID
    schema_version = SCHEMA_VERSION
    event_type = EVENT_TYPE
    sla_ttfa_ms = SLA_TTFA_MS

    def execute(
        self,
        tenant_id: str,
        actor_id: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        """Execute multilingual TTS synthesis and voice command parsing."""
        return synthesize_voice_stream(tenant_id, actor_id, payload)


def execute_r40_f29(
    tenant_id: str,
    actor_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Module-level entrypoint executing R40-F29 via default adapter."""
    return R02VoiceMultimodalAdapter().execute(tenant_id, actor_id, payload)
