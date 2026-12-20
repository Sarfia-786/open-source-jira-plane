"""Isolated verification test for R40-F80 (autonomous-natural-language-ai-execution)."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
APISERVER_DIR = REPO_ROOT / "apiserver"


def test_r40_f80_isolated_manifest_sql_and_ui() -> None:
    for entry in (str(REPO_ROOT), str(APISERVER_DIR)):
        if entry not in sys.path:
            sys.path.insert(0, entry)
    mod = importlib.import_module(
        "plane.r40_isolated.features.f80_autonomous_natural_language_ai_execu"
    )
    manifest = mod.MANIFEST
    assert manifest.feature_id == "R40-F80"
    assert (
        manifest.db_table
        == "open_source_jira_plane_autonomous_nl_executors_f80"
    )
    sql_path = (
        REPO_ROOT
        / "apiserver/plane/r40_isolated/sql/f80_autonomous_natural_language_ai_execu.sql"
    )
    assert sql_path.exists()
    sql_text = sql_path.read_text(encoding="utf-8")
    assert (
        "CREATE TABLE IF NOT EXISTS open_source_jira_plane_autonomous_nl_executors_f80"
        in sql_text
    )
    ui_path = (
        REPO_ROOT
        / "apps/web/components/r40-features/f80_autonomous_natural_language_ai_execu.tsx"
    )
    assert ui_path.exists()
    ui_text = ui_path.read_text(encoding="utf-8")
    assert (
        "/api/v2/open_source_jira_plane/autonomous-natural-language-ai-execution"
        in ui_text
    )
    assert 'credentials: "include"' in ui_text


def test_r40_f80_domain_files_importable() -> None:
    for entry in (str(REPO_ROOT), str(APISERVER_DIR)):
        if entry not in sys.path:
            sys.path.insert(0, entry)
    dom_files = [
        "ai/autonomous_nl_executor/__init__.py",
        "ai/autonomous_nl_executor/autonomous_nl_executor_adapter.py",
        "ai/autonomous_nl_executor/autonomous_nl_executor_schema.py",
        "ai/autonomous_nl_executor/autonomous_nl_executor_service.py",
    ]
    assert len(dom_files) >= 1
    for rel in dom_files:
        assert (REPO_ROOT / rel).exists()
        if rel.endswith("_schema.py") or rel.endswith("_service.py"):
            mod_name = rel[:-3].replace("/", ".")
            mod = importlib.import_module(mod_name)
            assert mod is not None
