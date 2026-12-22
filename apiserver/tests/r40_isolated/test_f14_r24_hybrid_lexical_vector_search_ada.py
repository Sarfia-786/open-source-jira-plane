"""Isolated verification test for R40-F14 (r24-hybrid-lexical-vector-search-adapter)."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
APISERVER_DIR = REPO_ROOT / "apiserver"


def test_r40_f14_isolated_manifest_sql_and_ui() -> None:
    for entry in (str(REPO_ROOT), str(APISERVER_DIR)):
        if entry not in sys.path:
            sys.path.insert(0, entry)
    mod = importlib.import_module(
        "plane.r40_isolated.features.f14_r24_hybrid_lexical_vector_search_ada"
    )
    manifest = mod.MANIFEST
    assert manifest.feature_id == "R40-F14"
    assert (
        manifest.db_table
        == "open_source_jira_plane_search_sync_checkpoints_f14"
    )
    sql_path = (
        REPO_ROOT
        / "apiserver/plane/r40_isolated/sql/f14_r24_hybrid_lexical_vector_search_ada.sql"
    )
    assert sql_path.exists()
    sql_text = sql_path.read_text(encoding="utf-8")
    assert (
        "CREATE TABLE IF NOT EXISTS open_source_jira_plane_search_sync_checkpoints_f14"
        in sql_text
    )
    ui_path = (
        REPO_ROOT
        / "apps/web/components/r40-features/f14_r24_hybrid_lexical_vector_search_ada.tsx"
    )
    assert ui_path.exists()
    ui_text = ui_path.read_text(encoding="utf-8")
    assert (
        "/api/v2/open_source_jira_plane/r24-hybrid-lexical-vector-search-adapter"
        in ui_text
    )
    assert 'credentials: "include"' in ui_text


def test_r40_f14_domain_files_importable() -> None:
    for entry in (str(REPO_ROOT), str(APISERVER_DIR)):
        if entry not in sys.path:
            sys.path.insert(0, entry)
    dom_files = [
        "search/meili/__init__.py",
        "search/meili/r24_hybrid_lexical_vector_search_adapter_adapter.py",
        "search/meili/r24_hybrid_lexical_vector_search_adapter_schema.py",
        "search/meili/r24_hybrid_lexical_vector_search_adapter_service.py",
    ]
    assert len(dom_files) >= 1
    for rel in dom_files:
        assert (REPO_ROOT / rel).exists()
        if rel.endswith("_schema.py") or rel.endswith("_service.py"):
            mod_name = rel[:-3].replace("/", ".")
            mod = importlib.import_module(mod_name)
            assert mod is not None
