from rest_framework.authentication import SessionAuthentication
from rest_framework.exceptions import PermissionDenied


class BrowserSessionAuthentication(SessionAuthentication):
    def authenticate_header(self, request):
        # Return 401 for a missing/expired session, 403 for a denied action.
        return "Session"

    def enforce_csrf(self, request):
        try:
            super().enforce_csrf(request)
        except PermissionDenied as exc:
            # Only a rejection before dispatch is safe for the client to retry.
            raise PermissionDenied(
                {"code": "csrf_failed", "error": "CSRF validation failed."}
            ) from exc


class LoginAuthentication(BrowserSessionAuthentication):
    def authenticate(self, request):
        # DRF normally skips CSRF for anonymous callers, including login.
        result = super().authenticate(request)
        if result is None:
            self.enforce_csrf(request)
        return result
