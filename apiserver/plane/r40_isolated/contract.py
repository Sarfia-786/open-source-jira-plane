"""Shared isolated feature contract & manifest helper."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class IsolatedFeatureManifest:
    feature_id: str
    issue_number: int
    batch_number: int
    slug: str
    db_table: str
    canonical_route: str
    alias_route: str
    domain_dir: str
