"""Discover declarative R40 modules without loading ORM models during setup."""

import re
from dataclasses import dataclass
from importlib import import_module
from pkgutil import iter_modules

from django.core.exceptions import ImproperlyConfigured

from . import features
from .contract import IsolatedFeatureManifest


@dataclass(frozen=True)
class Plugin:
    manifest: IsolatedFeatureManifest
    module: str
    package: bool
    enabled: bool
    roles: tuple[str, ...]

    def handler(self):
        source = self.module + ".views" if self.package else self.module
        handler = getattr(import_module(source), "handle", None)
        if not callable(handler):
            raise ImproperlyConfigured(f"Missing handle() on {source}")
        return handler

    def visible(self, principal):
        return self.enabled and bool(set(self.roles).intersection(principal.roles))


def discover(modules=None):
    """Index installed files deterministically. Manifest-only files stay unpublished."""
    if modules is None:
        modules = (
            (import_module(item.name), item.ispkg)
            for item in iter_modules(features.__path__, features.__name__ + ".")
            if not item.name.split(".")[-1].startswith("_")
        )
    seen = set()
    plugins = []
    for module, package in modules:
        spec = getattr(module, "MANIFEST", None)
        name = module.__name__.split(".")[-1]
        if not isinstance(spec, IsolatedFeatureManifest):
            raise ImproperlyConfigured(f"Missing manifest in {name}")
        match = re.fullmatch(r"f(0[1-9]|[1-7][0-9]|80)_[a-z0-9_]+", name)
        roles = getattr(module, "ROLES", ("owner", "admin", "member"))
        if (
            not match
            or spec.feature_id != "R40-F" + match[1]
            or spec.batch_number != (int(match[1]) + 4) // 5
            or spec.issue_number != (87 if int(match[1]) <= 40 else 91)
            or not re.fullmatch("[a-z0-9-]+", spec.slug)
            or not re.fullmatch("[a-z][a-z0-9_]{0,62}", spec.db_table)
            or spec.canonical_route
            not in (
                "/api/v2/open_source_jira_plane/" + spec.slug,
                "/open_source_jira_plane/" + spec.slug,
            )
            or (
                spec.alias_route
                and not re.fullmatch("/api/v2/r40/[a-z0-9-]+", spec.alias_route)
            )
            or not isinstance(roles, tuple)
            or not roles
            or not set(roles) <= {"owner", "admin", "member"}
        ):
            raise ImproperlyConfigured(f"Invalid feature contract in {name}")
        keys = {
            "id:" + spec.feature_id,
            "slug:" + spec.slug,
            "table:" + spec.db_table,
            spec.canonical_route,
        }
        if spec.alias_route:
            keys.add(spec.alias_route)
        if seen.intersection(keys):
            raise ImproperlyConfigured(f"Duplicate feature contract in {name}")
        seen.update(keys)
        enabled = getattr(module, "ENABLED", False)
        if type(enabled) is not bool:
            raise ImproperlyConfigured(f"Invalid ENABLED in {name}")
        plugins.append(Plugin(spec, module.__name__, package, enabled, roles))
    return tuple(sorted(plugins, key=lambda p: p.manifest.feature_id))


PLUGINS = discover()
FEATURE_APPS = [p.module for p in PLUGINS if p.package and p.enabled]


def catalog(principal):
    return [
        {"id": p.manifest.feature_id, "slug": p.manifest.slug}
        for p in PLUGINS
        if p.visible(principal)
    ]


def urlpatterns(plugins=PLUGINS):
    from django.urls import path

    from .dispatch import endpoint

    patterns = []
    for plugin in plugins:
        if not plugin.enabled:
            continue
        spec = plugin.manifest
        view = endpoint(plugin, plugin.handler())
        patterns.append(
            path(
                "api/workspaces/<slug:slug>/r40/" + spec.slug + "/",
                view,
                name=spec.feature_id,
            )
        )
        for route in (spec.canonical_route, spec.alias_route):
            if route:
                patterns.append(path(route.lstrip("/"), view))
    return patterns
