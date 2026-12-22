"""Isolated feature manifest for R40-F29 (r02-multilingual-tts-r10-voice-command-mode)."""

from __future__ import annotations

from plane.r40_isolated.contract import IsolatedFeatureManifest

MANIFEST = IsolatedFeatureManifest(
    feature_id="R40-F29",
    issue_number=87,
    batch_number=6,
    slug="r02-multilingual-tts-r10-voice-command-mode",
    db_table="open_source_jira_plane_audio_media_sessions_f29",
    canonical_route="/api/v2/open_source_jira_plane/r02-multilingual-tts-r10-voice-command-mode",
    alias_route="/api/v2/r40/voice-tts",
    domain_dir="voice/multimodal",
)
