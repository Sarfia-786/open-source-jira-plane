"""Isolated verification test for R40-F20 (stripe-usage-metering-self-serve-billing)."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
APISERVER_DIR = REPO_ROOT / "apiserver"


def test_r40_f20_isolated_manifest_sql_and_ui() -> None:
    for entry in (str(REPO_ROOT), str(APISERVER_DIR)):
        if entry not in sys.path:
            sys.path.insert(0, entry)
    mod = importlib.import_module(
        "plane.r40_isolated.features.f20_stripe_usage_metering_self_serve_bil"
    )
    manifest = mod.MANIFEST
    assert manifest.feature_id == "R40-F20"
    assert (
        manifest.db_table == "open_source_jira_plane_billing_entitlements_f20"
    )
    sql_path = (
        REPO_ROOT
        / "apiserver/plane/r40_isolated/sql/f20_stripe_usage_metering_self_serve_bil.sql"
    )
    assert sql_path.exists()
    sql_text = sql_path.read_text(encoding="utf-8")
    assert (
        "CREATE TABLE IF NOT EXISTS open_source_jira_plane_billing_entitlements_f20"
        in sql_text
    )
    ui_path = (
        REPO_ROOT
        / "apps/web/components/r40-features/f20_stripe_usage_metering_self_serve_bil.tsx"
    )
    assert ui_path.exists()
    ui_text = ui_path.read_text(encoding="utf-8")
    assert (
        "/api/v2/open_source_jira_plane/stripe-usage-metering-self-serve-billing"
        in ui_text
    )
    assert 'credentials: "include"' in ui_text


def test_r40_f20_domain_files_importable() -> None:
    for entry in (str(REPO_ROOT), str(APISERVER_DIR)):
        if entry not in sys.path:
            sys.path.insert(0, entry)
    dom_files = [
        "billing/metering/__init__.py",
        "billing/metering/stripe_usage_metering_self_serve_billing_adapter.py",
        "billing/metering/stripe_usage_metering_self_serve_billing_schema.py",
        "billing/metering/stripe_usage_metering_self_serve_billing_service.py",
    ]
    assert len(dom_files) >= 1
    for rel in dom_files:
        assert (REPO_ROOT / rel).exists()
        if rel.endswith("_schema.py") or rel.endswith("_service.py"):
            mod_name = rel[:-3].replace("/", ".")
            mod = importlib.import_module(mod_name)
            assert mod is not None
