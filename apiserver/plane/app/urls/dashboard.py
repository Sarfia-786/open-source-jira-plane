from django.urls import include, path
from rest_framework.routers import SimpleRouter

from plane.app.views import DashboardEndpoint, WidgetsEndpoint
from plane.app.views.workspace.draft import DraftViewSet
from plane.app.views.workspace.home import HomeEndpoint
from plane.app.views.workspace.quick_link import QuickLinkViewSet
from plane.app.views.workspace.recent_visit import RecentVisitViewSet
from plane.app.views.workspace.sticky import StickyViewSet

home = SimpleRouter()
home.register("quick-links", QuickLinkViewSet, basename="home-quick-link")
home.register("recent-visits", RecentVisitViewSet, basename="home-recent-visit")
home.register("stickies", StickyViewSet, basename="home-sticky")
home.register("drafts", DraftViewSet, basename="home-draft")


urlpatterns = [
    path("workspaces/<str:slug>/home/", HomeEndpoint.as_view(), name="workspace-home"),
    path("workspaces/<str:slug>/home/", include(home.urls)),
    path(
        "workspaces/<str:slug>/dashboard/",
        DashboardEndpoint.as_view(),
        name="dashboard",
    ),
    path(
        "workspaces/<str:slug>/dashboard/<uuid:dashboard_id>/",
        DashboardEndpoint.as_view(),
        name="dashboard",
    ),
    path(
        "dashboard/<uuid:dashboard_id>/widgets/<uuid:widget_id>/",
        WidgetsEndpoint.as_view(),
        name="widgets",
    ),
]
