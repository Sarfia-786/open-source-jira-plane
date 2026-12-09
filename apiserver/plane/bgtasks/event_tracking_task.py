import uuid

# third party imports
from celery import shared_task
from sentry_sdk import capture_exception
from posthog import Posthog

# module imports
from plane.license.utils.instance_value import get_posthog_configuration


@shared_task
def auth_events(user, email, user_agent, ip, event_name, medium, first_time):
    try:
        api_key, host = get_posthog_configuration()

        if api_key and host:
            posthog = Posthog(api_key, host=host)
            posthog.capture(
                email,
                event=event_name,
                properties={
                    "event_id": uuid.uuid4().hex,
                    "user": {"email": email, "id": str(user)},
                    "device_ctx": {
                        "ip": ip,
                        "user_agent": user_agent,
                    },
                    "medium": medium,
                    "first_time": first_time,
                },
            )
    except Exception as e:
        capture_exception(e)


@shared_task
def workspace_invite_event(
    user, email, user_agent, ip, event_name, accepted_from
):
    try:
        api_key, host = get_posthog_configuration()

        if api_key and host:
            posthog = Posthog(api_key, host=host)
            posthog.capture(
                email,
                event=event_name,
                properties={
                    "event_id": uuid.uuid4().hex,
                    "user": {"email": email, "id": str(user)},
                    "device_ctx": {
                        "ip": ip,
                        "user_agent": user_agent,
                    },
                    "accepted_from": accepted_from,
                },
            )
    except Exception as e:
        capture_exception(e)
