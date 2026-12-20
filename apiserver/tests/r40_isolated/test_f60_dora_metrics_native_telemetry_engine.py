"""Isolated verification test for R40-F60 (dora-metrics-native-telemetry-engine)."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
APISERVER_DIR = REPO_ROOT / "apiserver"


def test_r40_f60_isolated_manifest_sql_and_ui() -> None:
    for entry in (str(REPO_ROOT), str(APISERVER_DIR)):
        if entry not in sys.path:
            sys.path.insert(0, entry)
    mod = importlib.import_module(
        "plane.r40_isolated.features.f60_dora_metrics_native_telemetry_engine"
    )
    manifest = mod.MANIFEST
    assert manifest.feature_id == "R40-F60"
    assert manifest.db_table == "open_source_jira_plane_dora_telemetries_f60"
    sql_path = (
        REPO_ROOT
        / "apiserver/plane/r40_isolated/sql/f60_dora_metrics_native_telemetry_engine.sql"
    )
    assert sql_path.exists()
    sql_text = sql_path.read_text(encoding="utf-8")
    assert (
        "CREATE TABLE IF NOT EXISTS open_source_jira_plane_dora_telemetries_f60"
        in sql_text
    )
    ui_path = (
        REPO_ROOT
        / "apps/web/components/r40-features/f60_dora_metrics_native_telemetry_engine.tsx"
    )
    assert ui_path.exists()
    ui_text = ui_path.read_text(encoding="utf-8")
    assert (
        "/api/v2/open_source_jira_plane/dora-metrics-native-telemetry-engine"
        in ui_text
    )
    assert 'credentials: "include"' in ui_text


def test_r40_f60_domain_files_importable() -> None:
    for entry in (str(REPO_ROOT), str(APISERVER_DIR)):
        if entry not in sys.path:
            sys.path.insert(0, entry)
    dom_files = [
        "ai/dora_telemetry/__init__.py",
        "ai/dora_telemetry/dora_telemetry_adapter.py",
        "ai/dora_telemetry/dora_telemetry_schema.py",
        "ai/dora_telemetry/dora_telemetry_service.py",
    ]
    assert len(dom_files) >= 1
    for rel in dom_files:
        assert (REPO_ROOT / rel).exists()
        if rel.endswith("_schema.py") or rel.endswith("_service.py"):
            mod_name = rel[:-3].replace("/", ".")
            mod = importlib.import_module(mod_name)
            assert mod is not None
