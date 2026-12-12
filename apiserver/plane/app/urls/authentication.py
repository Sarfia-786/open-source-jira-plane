from django.urls import path

from plane.app.views import ApiTokenEndpoint
from plane.authentication.magic import (
    EmailCheckEndpoint,
    MagicGenerateEndpoint,
    MagicSignInEndpoint,
)
from plane.authentication.oauth import GithubStateEndpoint, OauthEndpoint
from plane.authentication.password import (
    ForgotPasswordEndpoint,
    ResetPasswordEndpoint,
    SignInEndpoint,
    SignUpEndpoint,
)
from plane.authentication.session import CsrfEndpoint, SignOutEndpoint


urlpatterns = [
    path("auth/csrf/", CsrfEndpoint.as_view(), name="csrf-token"),
    path("sign-up/", SignUpEndpoint.as_view(), name="sign-up"),
    path(
        "social-auth/github/state/",
        GithubStateEndpoint.as_view(),
        name="github-state",
    ),
    #  Social Auth
    path("email-check/", EmailCheckEndpoint.as_view(), name="email"),
    path("social-auth/", OauthEndpoint.as_view(), name="oauth"),
    # Auth
    path("sign-in/", SignInEndpoint.as_view(), name="sign-in"),
    path("sign-out/", SignOutEndpoint.as_view(), name="sign-out"),
    # magic sign in
    path(
        "magic-generate/",
        MagicGenerateEndpoint.as_view(),
        name="magic-generate",
    ),
    path(
        "magic-sign-in/", MagicSignInEndpoint.as_view(), name="magic-sign-in"
    ),
    path(
        "reset-password/<uidb64>/<token>/",
        ResetPasswordEndpoint.as_view(),
        name="password-reset",
    ),
    path(
        "forgot-password/",
        ForgotPasswordEndpoint.as_view(),
        name="forgot-password",
    ),
    # API Tokens
    path("api-tokens/", ApiTokenEndpoint.as_view(), name="api-tokens"),
    path(
        "api-tokens/<uuid:pk>/", ApiTokenEndpoint.as_view(), name="api-tokens"
    ),
    ## End API Tokens
]
