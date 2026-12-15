
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.urls import reverse

from rest_framework import status
from rest_framework.test import APITestCase

from orders.models import Order
from payments.models import Payment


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
        )

        self.other_order = Order.objects.create(
            user=self.other_user,
            subtotal=Decimal("3000000.00"),
            shipping_cost=Decimal("500000.00"),
            total=Decimal("3500000.00"),
        )

        self.client.force_authenticate(user=self.user)

        self.initiate_url = reverse("payment-initiate")
        self.history_url = reverse("payment-history")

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

    # 1. Initiate payment successfully

    def test_initiate_payment(self):
        response = self.initiate_payment()

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        self.assertEqual(
            Payment.objects.filter(order=self.order).count(),
            1,
        )

        self.assertEqual(
            response.data["provider"],
            "zarinpal",
        )

        self.assertEqual(
            response.data["status"],
            "pending",
        )

    # 2. Payment amount must come from the order

    def test_payment_amount_comes_from_order(self):
        response = self.initiate_payment()

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        payment = Payment.objects.get(order=self.order)

        self.assertEqual(
            payment.amount,
            self.order.total,
        )

    # 3. Duplicate request returns existing pending payment

    def test_duplicate_payment_returns_existing_pending_payment(self):
        first_response = self.initiate_payment()
        second_response = self.initiate_payment()

        self.assertEqual(
            first_response.status_code,
            status.HTTP_201_CREATED,
        )

        self.assertEqual(
            second_response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            first_response.data["id"],
            second_response.data["id"],
        )

        self.assertEqual(
            Payment.objects.filter(order=self.order).count(),
            1,
        )

    # 4. Cannot initiate payment for another user's order

    def test_cannot_pay_for_another_users_order(self):
        response = self.initiate_payment(self.other_order)

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

        self.assertFalse(
            Payment.objects.filter(order=self.other_order).exists()
        )

    # 5. Cannot pay for a cancelled order

    def test_cannot_pay_for_cancelled_order(self):
        self.order.status = "cancelled"
        self.order.save()

        response = self.initiate_payment()

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    # 6. Cannot pay for an already paid order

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
            status.HTTP_409_CONFLICT,
        )

    # 7. Payment history only contains current user's payments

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
            status.HTTP_200_OK,
        )

        results = response.data["results"]

        self.assertEqual(len(results), 1)

        self.assertEqual(
            results[0]["order"],
            self.order.id,
        )

    # 8. Retrieve payment details

    def test_payment_detail(self):
        payment = Payment.objects.create(
            order=self.order,
            provider="zarinpal",
            amount=self.order.total,
        )

        url = reverse(
            "payment-detail",
            kwargs={"reference": payment.reference},
        )

        response = self.client.get(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["reference"],
            str(payment.reference),
        )

    # 9. Cannot retrieve another user's payment

    def test_cannot_retrieve_another_users_payment(self):
        payment = Payment.objects.create(
            order=self.other_order,
            provider="zarinpal",
            amount=self.other_order.total,
        )

        url = reverse(
            "payment-detail",
            kwargs={"reference": payment.reference},
        )

        response = self.client.get(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    # 10. Unauthenticated users cannot access payment endpoints

    def test_unauthenticated_user_cannot_initiate_payment(self):
        self.client.force_authenticate(user=None)

        response = self.initiate_payment()

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

