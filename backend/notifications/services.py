
import logging

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.template.loader import render_to_string
from django.utils import timezone

from .models import Notification, NotificationDelivery


logger = logging.getLogger(__name__)


def _deliver_email(delivery_id, context):
    try:
        delivery = NotificationDelivery.objects.select_related(
            'notification',
            'notification__user',
        ).get(pk=delivery_id)

        delivery.attempts += 1
        delivery.save(update_fields=['attempts', 'updated_at'])

        notification = delivery.notification

        context = {
            'notification': notification,
            'user': notification.user,
            **context,
        }

        text_body = render_to_string(
            'notifications/email/default.txt',
            context,
        )

        html_body = render_to_string(
            'notifications/email/default.html',
            context,
        )

        email = EmailMultiAlternatives(
            subject=delivery.subject,
            body=text_body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[delivery.recipient],
        )

        email.attach_alternative(html_body, 'text/html')
        email.send(fail_silently=False)

        delivery.status = NotificationDelivery.Status.SENT
        delivery.sent_at = timezone.now()
        delivery.error_message = ''

        notification.email_status = Notification.EmailStatus.SENT
        notification.email_error = ''

        delivery.save(update_fields=[
            'status',
            'sent_at',
            'error_message',
            'updated_at',
        ])

        notification.save(update_fields=[
            'email_status',
            'email_error',
            'updated_at',
        ])

    except Exception as exc:
        logger.exception(
            'Notification email delivery failed. Delivery ID: %s',
            delivery_id,
        )

        try:
            delivery = NotificationDelivery.objects.select_related(
                'notification',
            ).get(pk=delivery_id)

            delivery.status = NotificationDelivery.Status.FAILED
            delivery.error_message = str(exc)

            delivery.notification.email_status = (
                Notification.EmailStatus.FAILED
            )
            delivery.notification.email_error = str(exc)

            delivery.save(update_fields=[
                'status',
                'error_message',
                'updated_at',
            ])

            delivery.notification.save(update_fields=[
                'email_status',
                'email_error',
                'updated_at',
            ])

        except NotificationDelivery.DoesNotExist:
            logger.error(
                'Notification delivery record %s no longer exists.',
                delivery_id,
            )


def create_notification(
    *,
    user,
    notification_type,
    title,
    message,
    metadata=None,
    email_subject=None,
    send_email=True,
):
    if not user or not user.is_authenticated:
        raise ValueError('A valid authenticated user is required.')

    if notification_type not in Notification.NotificationType.values:
        raise ValueError('Invalid notification type.')

    with transaction.atomic():
        notification = Notification.objects.create(
            user=user,
            notification_type=notification_type,
            title=title,
            message=message,
            metadata=metadata or {},
            email_status=(
                Notification.EmailStatus.PENDING
                if send_email and user.email
                else Notification.EmailStatus.NOT_REQUESTED
            ),
        )

        if send_email and user.email:
            delivery = NotificationDelivery.objects.create(
                notification=notification,
                recipient=user.email,
                subject=email_subject or title,
            )

            transaction.on_commit(
                lambda: _deliver_email(
                    delivery.pk,
                    {},
                )
            )

    return notification


def mark_notification_as_read(notification):
    notification.mark_as_read()
    return notification


def mark_all_notifications_as_read(user):
    return Notification.objects.filter(
        user=user,
        is_read=False,
    ).update(
        is_read=True,
        read_at=timezone.now(),
    )
