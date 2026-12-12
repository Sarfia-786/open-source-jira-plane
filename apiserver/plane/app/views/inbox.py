"""Compatibility exports for callers using the original inbox module."""

from .intake import InboxIssueViewSet, InboxViewSet

__all__ = ["InboxIssueViewSet", "InboxViewSet"]
