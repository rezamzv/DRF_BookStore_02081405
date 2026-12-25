
from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase
from django.urls import reverse

from rest_framework.test import APIClient

from .models import Notification, NotificationDelivery
from .services import (
    create_notification,
    mark_all_notifications_as_read,
)


User = get_user_model()


class NotificationServiceTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            email='notification@example.com',
            password='StrongPassword123!',
            first_name='Test',
            last_name='User',
            is_email_verified=True,
        )

    def test_create_notification(self):
        notification = create_notification(
            user=self.user,
            notification_type=Notification.NotificationType.ORDER,
            title='Order confirmed',
            message='Your order has been confirmed.',
            send_email=False,
        )

        self.assertEqual(notification.user, self.user)
        self.assertFalse(notification.is_read)
        self.assertEqual(
            notification.email_status,
            Notification.EmailStatus.NOT_REQUESTED,
        )

    def test_email_notification_is_sent(self):
        with self.captureOnCommitCallbacks(execute=True):
            notification = create_notification(
                user=self.user,
                notification_type=Notification.NotificationType.SYSTEM,
                title="Test notification",
                message="This is a test notification.",
                send_email=True,
            )

        notification.refresh_from_db()

        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(
            mail.outbox[0].subject,
            "Test notification",
        )
        self.assertEqual(
            notification.email_status,
            Notification.EmailStatus.SENT,
        )



    def test_email_delivery_is_recorded(self):
        with self.captureOnCommitCallbacks(execute=True):
            notification = create_notification(
                user=self.user,
                notification_type=Notification.NotificationType.SYSTEM,
                title="Delivery test",
                message="Testing email delivery recording.",
                send_email=True,
            )

        delivery = NotificationDelivery.objects.get(
            notification=notification
        )

        self.assertEqual(
            delivery.status,
            NotificationDelivery.Status.SENT,
        )
        self.assertEqual(delivery.attempts, 1)
        self.assertIsNotNone(delivery.sent_at)
        self.assertEqual(delivery.error_message, "")


    def test_notification_can_be_marked_read(self):
        notification = create_notification(
            user=self.user,
            notification_type=Notification.NotificationType.SYSTEM,
            title='Test',
            message='Test message',
            send_email=False,
        )

        notification.mark_as_read()

        notification.refresh_from_db()

        self.assertTrue(notification.is_read)
        self.assertIsNotNone(notification.read_at)

    def test_mark_all_notifications_read(self):
        for number in range(3):
            create_notification(
                user=self.user,
                notification_type=Notification.NotificationType.SYSTEM,
                title=f'Test {number}',
                message='Test message',
                send_email=False,
            )

        updated = mark_all_notifications_as_read(self.user)

        self.assertEqual(updated, 3)

        self.assertFalse(
            Notification.objects.filter(
                user=self.user,
                is_read=False,
            ).exists()
        )

    def test_invalid_notification_type(self):
        with self.assertRaises(ValueError):
            create_notification(
                user=self.user,
                notification_type='invalid',
                title='Test',
                message='Test',
                send_email=False,
            )


class NotificationAPITests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            email='api@example.com',
            password='StrongPassword123!',
            is_email_verified=True,
        )

        self.other_user = User.objects.create_user(
            email='other@example.com',
            password='StrongPassword123!',
            is_email_verified=True,
        )

        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

        self.notification = create_notification(
            user=self.user,
            notification_type=Notification.NotificationType.ORDER,
            title='Order confirmed',
            message='Your order has been confirmed.',
            send_email=False,
        )

    def test_list_own_notifications(self):
        response = self.client.get('/api/notifications/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 1)

    def test_customer_cannot_access_another_users_notification(self):
        notification = create_notification(
            user=self.other_user,
            notification_type=Notification.NotificationType.SYSTEM,
            title='Private',
            message='Private notification',
            send_email=False,
        )

        response = self.client.get(
            f'/api/notifications/{notification.pk}/',
        )

        self.assertEqual(response.status_code, 404)

    def test_mark_notification_read(self):
        response = self.client.post(
            f'/api/notifications/{self.notification.pk}/mark_read/',
        )

        self.assertEqual(response.status_code, 200)

        self.notification.refresh_from_db()
        self.assertTrue(self.notification.is_read)

    def test_unread_count(self):
        response = self.client.get(
            '/api/notifications/unread_count/',
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['unread_count'], 1)

    def test_mark_all_read(self):
        response = self.client.post(
            '/api/notifications/mark_all_read/',
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['updated_count'], 1)
