import ipaddress
import json
import re
import socket
from typing import NamedTuple
from urllib.parse import urlencode

import urllib3
from django.conf import settings
from sentry_sdk import capture_exception


CLOUD_DOMAINS = ("atl-paas.net", "atlassian.com", "atlassian.net", "jira.com")
DNS_LABEL = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
JIRA_HOST = re.compile(
    rf"(?:https://)?(?P<host>{DNS_LABEL}(?:\.{DNS_LABEL})+)"
    r"(?::(?P<port>[0-9]{1,5}))?/?",
    re.ASCII | re.IGNORECASE,
)
IPV6_GLOBAL_UNICAST = ipaddress.IPv6Network("2000::/3")


class JiraDestinationError(ValueError):
    pass


class JiraDestination(NamedTuple):
    host: str
    port: int
    address: str

    @property
    def authority(self):
        return self.host if self.port == 443 else f"{self.host}:{self.port}"


def _is_public_address(address):
    ip = ipaddress.ip_address(address)
    if not ip.is_global or ip.is_multicast or ip.is_reserved:
        return False
    if ip.version == 6:
        return (
            ip in IPV6_GLOBAL_UNICAST
            and ip.sixtofour is None
            and ip.teredo is None
        )
    return True


def resolve_jira_destination(value):
    match = JIRA_HOST.fullmatch(value) if isinstance(value, str) else None
    if not match:
        raise JiraDestinationError("Enter a valid HTTPS Jira hostname.")
    host = match["host"].lower()
    port = int(match["port"] or 443)
    if not 1 <= port <= 65535 or len(host) > 253:
        raise JiraDestinationError("Invalid Jira hostname or port.")
    authority = host if port == 443 else f"{host}:{port}"
    cloud = any(
        host == domain or host.endswith("." + domain)
        for domain in CLOUD_DOMAINS
    )
    if not cloud and authority not in settings.JIRA_IMPORT_ALLOWED_HOSTS:
        raise JiraDestinationError("This Jira host is not allowed.")

    try:
        answers = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise JiraDestinationError("Could not resolve the Jira host.") from exc
    addresses = [answer[4][0] for answer in answers]
    if not addresses or not all(_is_public_address(ip) for ip in addresses):
        raise JiraDestinationError(
            "The Jira host must resolve to public addresses."
        )
    return JiraDestination(host, port, addresses[0])


def validated_jira_metadata(metadata):
    if not isinstance(metadata, dict) or not metadata.get("cloud_hostname"):
        raise JiraDestinationError("Cloud hostname is required.")
    destination = resolve_jira_destination(metadata["cloud_hostname"])
    return {**metadata, "cloud_hostname": destination.authority}


def _jira_get(pool, path, **params):
    target = "/rest/api/3/" + path
    if params:
        target += "?" + urlencode(params)
    response = pool.urlopen("GET", target, redirect=False, retries=False)
    if 300 <= response.status < 400:
        raise JiraDestinationError("Jira redirects are not allowed.")
    if not 200 <= response.status < 300:
        raise JiraDestinationError("Jira rejected the request.")
    return json.loads(response.data)


def jira_project_issue_summary(email, api_token, project_key, hostname):
    project_key = project_key.strip().upper()
    if not re.fullmatch(r"[A-Z0-9]{1,10}", project_key):
        return {"error": "Invalid project key"}

    try:
        destination = resolve_jira_destination(hostname)
        headers = urllib3.make_headers(basic_auth=f"{email}:{api_token}")
        headers.update(
            {"Host": destination.authority, "Accept": "application/json"}
        )
        # Pin the connection to the checked IP, while retaining the Jira name
        # for HTTP routing, TLS SNI and certificate verification.
        with urllib3.HTTPSConnectionPool(
            destination.address,
            destination.port,
            server_hostname=destination.host,
            assert_hostname=destination.host,
            cert_reqs="CERT_REQUIRED",
            timeout=urllib3.Timeout(connect=5, read=15),
            headers=headers,
        ) as pool:
            project = f"project={project_key}"
            issues = _jira_get(
                pool, "search", jql=f"{project} AND issuetype!=Epic"
            )["total"]
            modules = _jira_get(
                pool, "search", jql=f"{project} AND issuetype=Epic"
            )["total"]
            statuses = _jira_get(pool, f"project/{project_key}/statuses")
            labels = _jira_get(pool, "label/", jql=project)["total"]
            users = _jira_get(pool, "users/search", jql=project)
        return {
            "issues": issues,
            "modules": modules,
            "labels": labels,
            "states": len(statuses),
            "users": [
                user
                for user in users
                if user.get("accountType") == "atlassian"
            ],
        }
    except JiraDestinationError as exc:
        return {"error": str(exc)}
    except Exception as exc:
        capture_exception(exc)
        return {
            "error": "Something went wrong could not fetch information from jira"
        }
