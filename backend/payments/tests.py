import requests
from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone

from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.test import APITestCase

from books.models import Book, BookEdition, Category
from orders.models import Order, OrderItem
from payments.models import Payment, Refund
from payments.refund_services import (
    create_refund_request,
    mark_refund_simulated,
    mark_refund_succeeded,
    review_refund,
)


User = get_user_model()


class PaymentTests(APITestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            email="customer@example.com",
            password="TestPassword123!",
        )

        self.other_user = User.objects.create_user(
            email="other@example.com",
            password="TestPassword123!",
        )

        self.order = Order.objects.create(
            user=self.user,
            subtotal=Decimal("5000000.00"),
            shipping_cost=Decimal("500000.00"),
            total=Decimal("5500000.00"),
            stock_deducted=True,
        )

        self.other_order = Order.objects.create(
            user=self.other_user,
            subtotal=Decimal("3000000.00"),
            shipping_cost=Decimal("500000.00"),
            total=Decimal("3500000.00"),
            stock_deducted=True,
        )

        self.client.force_authenticate(user=self.user)

        self.initiate_url = reverse("payment-initiate")
        self.history_url = reverse("payment-history")
        self.callback_url = reverse("payment-callback")

        self.authority = "A000000000000000000000000000123456"

        self.request_patcher = patch(
            "payments.views.ZarinPalGateway.request_payment",
            return_value={
                "data": {
                    "code": 100,
                    "authority": self.authority,
                },
                "errors": [],
            },
        )

        self.mock_request_payment = self.request_patcher.start()
        self.addCleanup(self.request_patcher.stop)

    def initiate_payment(self, order=None):
        if order is None:
            order = self.order

        return self.client.post(
            self.initiate_url,
            {
                "order_number": str(order.order_number),
                "provider": "zarinpal",
            },
            format="json",
        )

    def callback(self, authority=None, payment_status="OK"):
        if authority is None:
            authority = self.authority

        return self.client.get(
            self.callback_url,
            {
                "Authority": authority,
                "Status": payment_status,
            },
        )

    # -------------------------
    # Initiation tests
    # -------------------------

    def test_initiate_payment(self):
        response = self.initiate_payment()

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

        payment = Payment.objects.get(order=self.order)

        self.assertEqual(payment.provider, "zarinpal")
        self.assertEqual(payment.status, "pending")
        self.assertEqual(payment.authority, self.authority)

        self.assertIn("payment_url", response.data)
        self.assertIn(self.authority, response.data["payment_url"])

    def test_payment_amount_comes_from_order(self):
        response = self.initiate_payment()

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

        payment = Payment.objects.get(order=self.order)

        self.assertEqual(payment.amount, self.order.total)

    def test_duplicate_payment_returns_existing_payment(self):
        first_response = self.initiate_payment()
        second_response = self.initiate_payment()

        self.assertEqual(
            first_response.status_code,
            status.HTTP_201_CREATED
        )

        self.assertEqual(
            second_response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(
            first_response.data["id"],
            second_response.data["id"]
        )

        self.assertEqual(
            Payment.objects.filter(order=self.order).count(),
            1
        )

        self.assertEqual(self.mock_request_payment.call_count, 1)

    def test_cannot_pay_for_another_users_order(self):
        response = self.initiate_payment(self.other_order)

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND
        )

        self.assertFalse(
            Payment.objects.filter(order=self.other_order).exists()
        )

    def test_cannot_pay_for_cancelled_order(self):
        self.order.status = "cancelled"
        self.order.save(update_fields=["status"])

        response = self.initiate_payment()

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    def test_cannot_pay_for_already_paid_order(self):
        Payment.objects.create(
            order=self.order,
            provider="zarinpal",
            amount=self.order.total,
            status="succeeded",
        )

        response = self.initiate_payment()

        self.assertEqual(
            response.status_code,
            status.HTTP_409_CONFLICT
        )

    def test_cannot_pay_for_refund_required_order(self):
        Payment.objects.create(
            order=self.order,
            provider="zarinpal",
            amount=self.order.total,
            status="refund_required",
        )

        response = self.initiate_payment()

        self.assertEqual(
            response.status_code,
            status.HTTP_409_CONFLICT
        )

    def test_gateway_rejection_marks_payment_failed(self):
        self.mock_request_payment.return_value = {
            "data": {
                "code": -9,
            },
            "errors": [],
        }

        response = self.initiate_payment()

        self.assertEqual(
            response.status_code,
            status.HTTP_502_BAD_GATEWAY
        )

        payment = Payment.objects.get(order=self.order)

        self.assertEqual(payment.status, "failed")

    @patch('payments.views.ZarinPalGateway.request_payment')
    def test_gateway_connection_error(self, mock_request_payment):
        mock_request_payment.side_effect = requests.ConnectionError(
            'Gateway connection failed.'
        )

        response = self.initiate_payment()

        self.assertEqual(response.status_code, status.HTTP_202_ACCEPTED)

        payment = Payment.objects.get(order=self.order)

        self.assertEqual(payment.status, 'initiation_unknown')
        self.assertIsNone(payment.authority)

    def test_cannot_initiate_payment_for_expired_order(self):
        self.order.reservation_expires_at = (
            timezone.now() - timedelta(minutes=1)
        )
        self.order.save(update_fields=["reservation_expires_at"])

        response = self.initiate_payment()

        self.assertEqual(
            response.status_code,
            status.HTTP_410_GONE
        )

        self.assertFalse(
            Payment.objects.filter(order=self.order).exists()
        )

        self.mock_request_payment.assert_not_called()

    # -------------------------
    # Callback helpers
    # -------------------------

    def create_pending_payment(self):
        return Payment.objects.create(
            order=self.order,
            provider="zarinpal",
            amount=self.order.total,
            authority=self.authority,
            status="pending",
        )

    def create_callback_payment(self):
        return Payment.objects.create(
            order=self.order,
            provider="zarinpal",
            amount=self.order.total,
            authority=self.authority,
            status="pending",
        )

    # -------------------------
    # Callback tests
    # -------------------------

    @patch("payments.views.ZarinPalGateway.verify_payment")
    def test_successful_payment_callback(self, mock_verify):
        payment = self.create_pending_payment()

        mock_verify.return_value = {
            "data": {
                "code": 100,
                "ref_id": 123456789,
            },
            "errors": [],
        }

        response = self.callback()

        payment.refresh_from_db()

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(payment.status, "succeeded")
        self.assertEqual(payment.transaction_id, "123456789")
        self.assertIsNotNone(payment.paid_at)

        mock_verify.assert_called_once()

    @patch("payments.views.ZarinPalGateway.verify_payment")
    def test_already_verified_payment_callback(self, mock_verify):
        payment = self.create_pending_payment()

        mock_verify.return_value = {
            "data": {
                "code": 101,
                "ref_id": 987654321,
            },
            "errors": [],
        }

        response = self.callback()

        payment.refresh_from_db()

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(payment.status, "succeeded")
        self.assertEqual(payment.transaction_id, "987654321")

        mock_verify.assert_called_once()

    @patch("payments.views.ZarinPalGateway.verify_payment")
    def test_cancelled_payment_callback(self, mock_verify):
        payment = self.create_pending_payment()

        response = self.callback(payment_status="NOK")

        payment.refresh_from_db()

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        # NOK is an untrusted callback parameter.
        # It must not change the payment status.
        self.assertEqual(payment.status, "pending")

        mock_verify.assert_not_called()

    @patch("payments.views.ZarinPalGateway.verify_payment")
    def test_failed_payment_verification(self, mock_verify):
        payment = self.create_pending_payment()

        mock_verify.return_value = {
            "data": {
                "code": -51,
            },
            "errors": [],
        }

        response = self.callback()

        payment.refresh_from_db()

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.assertEqual(payment.status, "failed")

    @patch('payments.views.ZarinPalGateway.verify_payment')
    def test_verification_connection_error(self, mock_verify):
        payment = self.create_callback_payment()
        mock_verify.side_effect = requests.ConnectionError(
            'Gateway connection failed.'
        )

        response = self.callback()

        self.assertEqual(response.status_code, status.HTTP_202_ACCEPTED)

        payment.refresh_from_db()

        self.assertEqual(payment.status, 'verification_unknown')
        self.assertIsNone(payment.verification_token)
        self.assertIsNone(payment.transaction_id)

    @patch("payments.views.ZarinPalGateway.verify_payment")
    def test_successful_callback_is_idempotent(self, mock_verify):
        payment = self.create_pending_payment()

        payment.status = "succeeded"
        payment.transaction_id = "123456789"
        payment.save()

        response = self.callback()

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(
            response.data["transaction_id"],
            "123456789"
        )

        mock_verify.assert_not_called()

    def test_callback_with_unknown_authority(self):
        response = self.callback(
            authority="UNKNOWN_AUTHORITY"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND
        )

    # -------------------------
    # History and detail tests
    # -------------------------

    def test_payment_history(self):
        Payment.objects.create(
            order=self.order,
            provider="zarinpal",
            amount=self.order.total,
        )

        Payment.objects.create(
            order=self.other_order,
            provider="zarinpal",
            amount=self.other_order.total,
        )

        response = self.client.get(self.history_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        results = response.data["results"]

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["order"], self.order.id)

    def test_payment_detail(self):
        payment = Payment.objects.create(
            order=self.order,
            provider="zarinpal",
            amount=self.order.total,
        )

        url = reverse(
            "payment-detail",
            kwargs={"reference": payment.reference}
        )

        response = self.client.get(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(
            response.data["reference"],
            str(payment.reference)
        )

    def test_cannot_retrieve_another_users_payment(self):
        payment = Payment.objects.create(
            order=self.other_order,
            provider="zarinpal",
            amount=self.other_order.total,
        )

        url = reverse(
            "payment-detail",
            kwargs={"reference": payment.reference}
        )

        response = self.client.get(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND
        )

    def test_unauthenticated_user_cannot_initiate_payment(self):
        self.client.force_authenticate(user=None)

        response = self.initiate_payment()

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )

    # -------------------------
    # Order integration tests
    # -------------------------

    @patch("payments.views.ZarinPalGateway.verify_payment")
    def test_successful_payment_updates_order_status(self, mock_verify):
        payment = self.create_callback_payment()

        mock_verify.return_value = {
            "data": {
                "code": 100,
                "ref_id": 123456789,
            },
            "errors": [],
        }

        response = self.callback(authority=payment.authority)

        payment.refresh_from_db()
        self.order.refresh_from_db()

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(payment.status, "succeeded")
        self.assertEqual(payment.transaction_id, "123456789")
        self.assertEqual(self.order.status, "processing")

        mock_verify.assert_called_once()

    @patch("payments.views.ZarinPalGateway.verify_payment")
    def test_successful_callback_updates_payment_and_order(self, mock_verify):
        payment = self.create_callback_payment()

        mock_verify.return_value = {
            "data": {
                "code": 100,
                "ref_id": 123456789,
            },
            "errors": [],
        }

        response = self.callback(authority=payment.authority)

        payment.refresh_from_db()
        self.order.refresh_from_db()

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(payment.status, "succeeded")
        self.assertEqual(payment.transaction_id, "123456789")
        self.assertIsNotNone(payment.paid_at)
        self.assertEqual(self.order.status, "processing")

        mock_verify.assert_called_once()

    @patch("payments.views.ZarinPalGateway.verify_payment")
    def test_already_verified_callback_does_not_verify_again(self, mock_verify):
        payment = self.create_callback_payment()

        payment.status = "succeeded"
        payment.transaction_id = "123456789"
        payment.save()

        response = self.callback(authority=payment.authority)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        mock_verify.assert_not_called()

    @patch("payments.views.ZarinPalGateway.verify_payment")
    def test_cancelled_callback_does_not_verify(self, mock_verify):
        payment = self.create_callback_payment()

        response = self.callback(
            authority=payment.authority,
            payment_status="NOK",
        )

        payment.refresh_from_db()

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.assertEqual(payment.status, "pending")

        mock_verify.assert_not_called()

    @patch("payments.views.ZarinPalGateway.verify_payment")
    def test_failed_verification_marks_payment_failed(self, mock_verify):
        payment = self.create_callback_payment()

        mock_verify.return_value = {
            "data": {
                "code": -9,
            },
            "errors": [],
        }

        response = self.callback(authority=payment.authority)

        payment.refresh_from_db()

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.assertEqual(payment.status, "failed")

    @patch('payments.views.ZarinPalGateway.verify_payment')
    def test_network_error_restores_pending_status(self, mock_verify):
        payment = self.create_callback_payment()
        mock_verify.side_effect = requests.ConnectionError(
            'Gateway connection failed.'
        )

        response = self.callback()

        self.assertEqual(response.status_code, status.HTTP_202_ACCEPTED)

        payment.refresh_from_db()

        self.assertEqual(payment.status, 'verification_unknown')
        self.assertIsNone(payment.verification_token)
        self.assertIsNone(payment.transaction_id)

    @patch("payments.views.ZarinPalGateway.verify_payment")
    def test_stale_processing_payment_can_be_retried(self, mock_verify):
        payment = self.create_callback_payment()

        payment.status = "processing"
        payment.save()

        Payment.objects.filter(id=payment.id).update(
            updated_at=timezone.now() - timedelta(minutes=15)
        )

        mock_verify.return_value = {
            "data": {
                "code": 100,
                "ref_id": 987654321,
            },
            "errors": [],
        }

        response = self.callback(authority=payment.authority)

        payment.refresh_from_db()

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(payment.status, "succeeded")

        mock_verify.assert_called_once()

    @patch("payments.views.ZarinPalGateway.verify_payment")
    def test_successful_payment_does_not_deduct_stock_again(self, mock_verify):
        category = Category.objects.create(
            name="Inventory Test",
            slug="inventory-test",
        )

        book = Book.objects.create(
            title="Inventory Test Book",
            category=category,
            price=Decimal("25.00"),
        )

        edition = BookEdition.objects.create(
            book=book,
            format="paperback",
            price=Decimal("25.00"),
            stock_quantity=8,
            is_available=True,
        )

        self.order.stock_deducted = True
        self.order.save(update_fields=["stock_deducted"])

        OrderItem.objects.create(
            order=self.order,
            edition=edition,
            book_title=book.title,
            edition_format=edition.format,
            unit_price=edition.price,
            quantity=2,
            subtotal=Decimal("50.00"),
        )

        payment = self.create_callback_payment()

        mock_verify.return_value = {
            "data": {
                "code": 100,
                "ref_id": 123456789,
            },
            "errors": [],
        }

        response = self.callback(authority=payment.authority)

        edition.refresh_from_db()
        payment.refresh_from_db()

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(payment.status, "succeeded")
        self.assertEqual(edition.stock_quantity, 8)

    @patch("payments.views.ZarinPalGateway.verify_payment")
    def test_late_successful_payment_requires_refund(self, mock_verify):
        payment = self.create_callback_payment()

        self.order.status = "cancelled"
        self.order.stock_deducted = False
        self.order.save(update_fields=[
            "status",
            "stock_deducted",
        ])

        mock_verify.return_value = {
            "data": {
                "code": 100,
                "ref_id": 123456789,
            },
            "errors": [],
        }

        response = self.callback(authority=payment.authority)

        payment.refresh_from_db()

        self.assertEqual(
            response.status_code,
            status.HTTP_409_CONFLICT
        )

        self.assertEqual(payment.status, "refund_required")
        self.assertEqual(payment.transaction_id, "123456789")
        self.assertIsNotNone(payment.paid_at)

        mock_verify.assert_called_once()

    @patch(
        'payments.management.commands.reconcile_payments.ZarinPalGateway.verify_payment' 
        )
    @patch(
        'payments.management.commands.reconcile_payments.ZarinPalGateway.inquire_payment'
    )
    def test_reconciliation_successful_payment(
        self,
        mock_inquiry,
        mock_verify,
    ):
        payment = self.create_callback_payment()
        payment.status = 'verification_unknown'
        payment.gateway_response = {'original': 'preserved'}
        payment.save()

        Payment.objects.filter(pk=payment.pk).update(
            updated_at=timezone.now() - timedelta(minutes=5)
        )

        mock_inquiry.return_value = {
            'data': {'code': 100},
            'errors': [],
        }

        mock_verify.return_value = {
            'data': {
                'code': 100,
                'ref_id': 987654321,
                'amount': int(payment.amount),
            },
            'errors': [],
        }

        call_command('reconcile_payments')

        payment.refresh_from_db()
        self.order.refresh_from_db()

        self.assertEqual(payment.status, 'succeeded')
        self.assertEqual(payment.transaction_id, '987654321')
        self.assertEqual(self.order.status, 'processing')
        mock_inquiry.assert_called_once_with(payment.authority)
        mock_verify.assert_called_once()


    @patch(
        'payments.management.commands.reconcile_payments.ZarinPalGateway.inquire_payment'
    )
    def test_reconciliation_unresolved_inquiry(
        self,
        mock_inquiry,
    ):
        payment = self.create_callback_payment()
        payment.status = 'verification_unknown'
        payment.gateway_response = {'original': 'preserved'}
        payment.save()

        Payment.objects.filter(pk=payment.pk).update(
            updated_at=timezone.now() - timedelta(minutes=5)
        )

        mock_inquiry.return_value = {
            'data': {'code': -1},
            'errors': [],
        }

        call_command('reconcile_payments')

        payment.refresh_from_db()

        self.assertEqual(payment.status, 'verification_unknown')
        self.assertEqual(
            payment.gateway_response['original'],
            'preserved',
        )
        self.assertEqual(
            payment.gateway_response['reconciliation']['result'],
            'unresolved',
        )


    @patch(
        'payments.management.commands.reconcile_payments.ZarinPalGateway.inquire_payment'
    )
    def test_reconciliation_network_error(
        self,
        mock_inquiry,
    ):
        payment = self.create_callback_payment()
        payment.status = 'verification_unknown'
        payment.save()

        Payment.objects.filter(pk=payment.pk).update(
            updated_at=timezone.now() - timedelta(minutes=5)
        )

        mock_inquiry.side_effect = requests.ConnectionError(
            'Gateway unavailable.'
        )

        call_command('reconcile_payments')

        payment.refresh_from_db()

        self.assertEqual(payment.status, 'verification_unknown')

    def test_customer_can_request_partial_refund(self):
        payment = self.create_callback_payment()
        payment.status = 'succeeded'
        payment.save(update_fields=['status'])

        amount = payment.amount / 2

        refund = create_refund_request(
            payment_id=payment.id,
            user=payment.order.user,
            amount=amount,
            reason='customer_request',
            description='Partial refund request.',
        )

        self.assertEqual(refund.status, 'requested')
        self.assertEqual(refund.amount, amount)
        self.assertEqual(refund.payment, payment)


    def test_refund_request_cannot_exceed_remaining_amount(self):
        payment = self.create_callback_payment()
        payment.status = 'succeeded'
        payment.save(update_fields=['status'])

        create_refund_request(
            payment_id=payment.id,
            user=payment.order.user,
            amount=payment.amount / 2,
            reason='customer_request',
        )

        with self.assertRaises(ValidationError):
            create_refund_request(
                payment_id=payment.id,
                user=payment.order.user,
                amount=payment.amount,
                reason='customer_request',
            )


    def test_staff_can_approve_refund(self):
        payment = self.create_callback_payment()
        payment.status = 'succeeded'
        payment.save(update_fields=['status'])

        refund = create_refund_request(
            payment_id=payment.id,
            user=payment.order.user,
            amount=payment.amount / 2,
            reason='customer_request',
        )

        reviewed = review_refund(
            refund_id=refund.id,
            staff_user=payment.order.user,
            approve=True,
            staff_note='Approved.',
        )

        self.assertEqual(reviewed.status, 'approved')
        self.assertEqual(reviewed.staff_note, 'Approved.')


    def test_staff_can_reject_refund(self):
        payment = self.create_callback_payment()
        payment.status = 'succeeded'
        payment.save(update_fields=['status'])

        refund = create_refund_request(
            payment_id=payment.id,
            user=payment.order.user,
            amount=payment.amount / 2,
            reason='customer_request',
        )

        reviewed = review_refund(
            refund_id=refund.id,
            staff_user=payment.order.user,
            approve=False,
            staff_note='Rejected.',
        )

        self.assertEqual(reviewed.status, 'rejected')


    def test_successful_partial_refund_updates_payment_status(self):
        payment = self.create_callback_payment()
        payment.status = 'succeeded'
        payment.save(update_fields=['status'])

        refund = create_refund_request(
            payment_id=payment.id,
            user=payment.order.user,
            amount=payment.amount / 2,
            reason='customer_request',
        )

        refund.status = 'processing'
        refund.save(update_fields=['status'])

        mark_refund_succeeded(
            refund_id=refund.id,
            gateway_response={'success': True},
        )

        payment.refresh_from_db()
        refund.refresh_from_db()

        self.assertEqual(refund.status, 'succeeded')
        self.assertEqual(payment.status, 'partially_refunded')


    def test_full_refund_updates_payment_status(self):
        payment = self.create_callback_payment()
        payment.status = 'succeeded'
        payment.save(update_fields=['status'])

        refund = create_refund_request(
            payment_id=payment.id,
            user=payment.order.user,
            amount=payment.amount,
            reason='customer_request',
        )

        refund.status = 'processing'
        refund.save(update_fields=['status'])

        mark_refund_succeeded(
            refund_id=refund.id,
            gateway_response={'success': True},
        )

        payment.refresh_from_db()

        self.assertEqual(payment.status, 'refunded')


    def test_only_requested_refunds_can_be_reviewed(self):
        payment = self.create_callback_payment()
        payment.status = 'succeeded'
        payment.save(update_fields=['status'])

        refund = create_refund_request(
            payment_id=payment.id,
            user=payment.order.user,
            amount=payment.amount / 2,
            reason='customer_request',
        )

        review_refund(
            refund_id=refund.id,
            staff_user=payment.order.user,
            approve=True,
        )

        with self.assertRaises(ValidationError):
            review_refund(
                refund_id=refund.id,
                staff_user=payment.order.user,
                approve=False,
            )

    def test_approved_refund_can_be_simulated(self):
        payment = self.create_callback_payment()
        payment.status = 'succeeded'
        payment.save(update_fields=['status'])

        refund = create_refund_request(
            payment_id=payment.id,
            user=payment.order.user,
            amount=payment.amount,
            reason='customer_request',
        )

        review_refund(
            refund_id=refund.id,
            staff_user=payment.order.user,
            approve=True,
        )

        result = mark_refund_simulated(refund_id=refund.id)

        result.refresh_from_db()
        payment.refresh_from_db()

        self.assertEqual(result.status, 'simulated')
        self.assertTrue(result.gateway_response['simulated'])
        self.assertIsNotNone(result.processed_at)

        # A simulation must never change the actual payment status.
        self.assertEqual(payment.status, 'succeeded')


    def test_simulated_refund_is_idempotent(self):
        payment = self.create_callback_payment()
        payment.status = 'succeeded'
        payment.save(update_fields=['status'])

        refund = create_refund_request(
            payment_id=payment.id,
            user=payment.order.user,
            amount=payment.amount,
            reason='customer_request',
        )

        review_refund(
            refund_id=refund.id,
            staff_user=payment.order.user,
            approve=True,
        )

        first_result = mark_refund_simulated(refund_id=refund.id)
        first_processed_at = first_result.processed_at

        second_result = mark_refund_simulated(refund_id=refund.id)

        self.assertEqual(second_result.status, 'simulated')
        self.assertEqual(second_result.processed_at, first_processed_at)


    def test_unapproved_refund_cannot_be_simulated(self):
        payment = self.create_callback_payment()
        payment.status = 'succeeded'
        payment.save(update_fields=['status'])

        refund = create_refund_request(
            payment_id=payment.id,
            user=payment.order.user,
            amount=payment.amount,
            reason='customer_request',
        )

        with self.assertRaises(ValidationError):
            mark_refund_simulated(refund_id=refund.id)


    def test_simulated_refund_reserves_refundable_amount(self):
        payment = self.create_callback_payment()
        payment.status = 'succeeded'
        payment.save(update_fields=['status'])

        refund = create_refund_request(
            payment_id=payment.id,
            user=payment.order.user,
            amount=payment.amount,
            reason='customer_request',
        )

        review_refund(
            refund_id=refund.id,
            staff_user=payment.order.user,
            approve=True,
        )

        mark_refund_simulated(refund_id=refund.id)

        with self.assertRaises(ValidationError):
            create_refund_request(
                payment_id=payment.id,
                user=payment.order.user,
                amount=1,
                reason='customer_request',
            )


    def create_staff_user(self):
        return type(self.user).objects.create_user(
            email='staff@example.com',
            password='TestPassword123!',
            is_staff=True,
        )


    def create_succeeded_payment(self, order=None):
        order = order or self.order

        return Payment.objects.create(
            order=order,
            provider='zarinpal',
            amount=order.total,
            status='succeeded',
        )


    def create_requested_refund(self, payment=None, user=None):
        payment = payment or self.create_succeeded_payment()
        user = user or payment.order.user

        return create_refund_request(
            payment_id=payment.id,
            user=user,
            amount=payment.amount / 2,
            reason='customer_request',
            description='API test refund.',
        )


    def test_customer_can_request_refund_through_api(self):
        payment = self.create_succeeded_payment()

        response = self.client.post(
            reverse(
                'refund-request',
                kwargs={'payment_id': payment.id},
            ),
            {
                'amount': str(payment.amount / 2),
                'reason': 'customer_request',
                'description': 'API refund request.',
            },
            format='json',
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['status'], 'requested')

        self.assertTrue(
            Refund.objects.filter(
                payment=payment,
                requested_by=self.user,
                status='requested',
            ).exists()
        )


    def test_customer_cannot_request_refund_for_another_user_payment(self):
        payment = self.create_succeeded_payment(self.other_order)

        response = self.client.post(
            reverse(
                'refund-request',
                kwargs={'payment_id': payment.id},
            ),
            {
                'amount': str(payment.amount / 2),
                'reason': 'customer_request',
            },
            format='json',
        )

        self.assertEqual(response.status_code, 404)
        self.assertFalse(Refund.objects.filter(payment=payment).exists())


    def test_unauthenticated_user_cannot_request_refund(self):
        payment = self.create_succeeded_payment()
        self.client.force_authenticate(user=None)

        response = self.client.post(
            reverse(
                'refund-request',
                kwargs={'payment_id': payment.id},
            ),
            {
                'amount': str(payment.amount / 2),
                'reason': 'customer_request',
            },
            format='json',
        )

        self.assertEqual(response.status_code, 401)


    def test_customer_can_only_see_own_refunds(self):
        own_refund = self.create_requested_refund()
        other_payment = self.create_succeeded_payment(self.other_order)
        other_refund = self.create_requested_refund(
            payment=other_payment,
            user=self.other_user,
        )

        response = self.client.get(reverse('my-refunds'))

        self.assertEqual(response.status_code, 200)

        returned_ids = {
            item['id'] for item in response.data
        }

        self.assertIn(own_refund.id, returned_ids)
        self.assertNotIn(other_refund.id, returned_ids)


    def test_customer_cannot_access_staff_refund_list(self):
        response = self.client.get(reverse('staff-refunds'))

        self.assertEqual(response.status_code, 403)


    def test_customer_cannot_review_refund(self):
        refund = self.create_requested_refund()

        response = self.client.post(
            reverse(
                'staff-refund-review',
                kwargs={'refund_id': refund.id},
            ),
            {
                'approve': True,
                'staff_note': 'Approved.',
            },
            format='json',
        )

        self.assertEqual(response.status_code, 403)

        refund.refresh_from_db()
        self.assertEqual(refund.status, 'requested')


    def test_staff_can_review_refund_through_api(self):
        refund = self.create_requested_refund()
        staff_user = self.create_staff_user()
        self.client.force_authenticate(user=staff_user)

        response = self.client.post(
            reverse(
                'staff-refund-review',
                kwargs={'refund_id': refund.id},
            ),
            {
                'approve': True,
                'staff_note': 'Approved by staff.',
            },
            format='json',
        )

        self.assertEqual(response.status_code, 200)

        refund.refresh_from_db()
        self.assertEqual(refund.status, 'approved')
        self.assertEqual(refund.reviewed_by, staff_user)


    def test_staff_can_list_refunds_through_api(self):
        refund = self.create_requested_refund()
        staff_user = self.create_staff_user()
        self.client.force_authenticate(user=staff_user)

        response = self.client.get(reverse('staff-refunds'))

        self.assertEqual(response.status_code, 200)

        returned_ids = {
            item['id'] for item in response.data
        }

        self.assertIn(refund.id, returned_ids)


    def test_staff_can_simulate_approved_refund_through_api(self):
        refund = self.create_requested_refund()

        staff_user = self.create_staff_user()
        review_refund(
            refund_id=refund.id,
            staff_user=staff_user,
            approve=True,
        )

        self.client.force_authenticate(user=staff_user)

        response = self.client.post(
            reverse(
                'staff-refund-execute',
                kwargs={'refund_id': refund.id},
            ),
            {},
            format='json',
        )

        self.assertEqual(response.status_code, 200)

        refund.refresh_from_db()
        self.assertEqual(refund.status, 'simulated')
        self.assertTrue(refund.gateway_response['simulated'])


    def test_customer_cannot_execute_refund(self):
        refund = self.create_requested_refund()
        staff_user = self.create_staff_user()

        review_refund(
            refund_id=refund.id,
            staff_user=staff_user,
            approve=True,
        )

        self.client.force_authenticate(user=self.user)

        response = self.client.post(
            reverse(
                'staff-refund-execute',
                kwargs={'refund_id': refund.id},
            ),
            {},
            format='json',
        )

        self.assertEqual(response.status_code, 403)

        refund.refresh_from_db()
        self.assertEqual(refund.status, 'approved')
