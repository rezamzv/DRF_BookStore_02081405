
import json
import logging

from django.core.serializers.json import DjangoJSONEncoder

from .services import create_notification


logger = logging.getLogger(__name__)


def notify_user(
    *,
    user,
    notification_type,
    title,
    message,
    metadata=None,
):
    """
    Safely create an in-app notification.

    Converts UUID, Decimal, date, and datetime values
    into JSON-compatible representations.

    Notification failures must not interrupt the main
    business operation.
    """
    try:
        safe_metadata = json.loads(
            json.dumps(
                metadata or {},
                cls=DjangoJSONEncoder,
            )
        )

        return create_notification(
            user=user,
            notification_type=notification_type,
            title=title,
            message=message,
            metadata=safe_metadata,
            send_email=False,
        )

    except Exception:
        logger.exception(
            "Failed to create notification for user %s",
            getattr(user, 'pk', None),
        )
        return None
