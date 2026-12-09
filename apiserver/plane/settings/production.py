"""Production settings"""
from .common import *  # noqa

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = int(os.environ.get("DEBUG", 0)) == 1

# Honor the 'X-Forwarded-Proto' header for request.is_secure()
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# Scout Settings
SCOUT_KEY = os.environ.get("SCOUT_KEY", "")
SCOUT_MONITOR = os.environ.get("SCOUT_MONITOR") == "1" and bool(SCOUT_KEY)
if SCOUT_MONITOR:
    INSTALLED_APPS += ("scout_apm.django",)
    SCOUT_NAME = "Open Source Jira Plane"
