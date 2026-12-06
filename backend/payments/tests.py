
from decimal import Decimal

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import CustomUser
from orders.models import Order
from payments.models import Payment


class PaymentTests(APITestCase):

    def setUp(self):
        self.user = CustomUser.objects.create_user(
            email='user@example.com',
            password='TestPassword123!'
        )

        self.other_user = CustomUser.objects.create_user(
            email='other@example.com',
            password='TestPassword123!'
        )

        self.client.force_authenticate(user=self.user)

        self.order = Order.objects.create(
            user=self.user,
            subtotal=Decimal('50.00'),
            shipping_cost=Decimal('5.00'),
            total=Decimal('55.00'),
        )

        self.other_order = Order.objects.create(
            user=self.other_user,
            subtotal=Decimal('30.00'),
            total=Decimal('30.00'),
        )

    def initiate_payment(self, order=None, provider='manual'):
        order = order or self.order

        return self.client.post(
            reverse('payment-initiate'),
            {
                'order_number': str(order.order_number),
                'provider': provider,
            },
            format='json'
        )

    def test_initiate_payment(self):
        response = self.initiate_payment()

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        payment = Payment.objects.get(order=self.order)

        self.assertEqual(payment.amount, Decimal('55.00'))
        self.assertEqual(payment.status, 'pending')
        self.assertEqual(payment.provider, 'manual')

    def test_payment_amount_comes_from_order(self):
        response = self.initiate_payment()

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['amount'], '55.00')

    def test_duplicate_payment_returns_existing_pending_payment(self):
        first_response = self.initiate_payment()
        second_response = self.initiate_payment()

        self.assertEqual(first_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(second_response.status_code, status.HTTP_200_OK)
        self.assertEqual(Payment.objects.filter(order=self.order).count(), 1)

    def test_cannot_pay_for_another_users_order(self):
        response = self.initiate_payment(order=self.other_order)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_cannot_pay_for_cancelled_order(self):
        self.order.status = 'cancelled'
        self.order.save()

        response = self.initiate_payment()

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_cannot_pay_for_already_paid_order(self):
        Payment.objects.create(
            order=self.order,
            provider='manual',
            amount=Decimal('55.00'),
            status='succeeded',
        )

        response = self.initiate_payment()

        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)

    def test_payment_history(self):
        Payment.objects.create(
            order=self.order,
            provider='manual',
            amount=Decimal('55.00'),
        )

        response = self.client.get(reverse('payment-history'))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)

    def test_payment_detail(self):
        payment = Payment.objects.create(
            order=self.order,
            provider='manual',
            amount=Decimal('55.00'),
        )

        response = self.client.get(
            reverse(
                'payment-detail',
                kwargs={'reference': payment.reference}
            )
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_cannot_access_another_users_payment(self):
        payment = Payment.objects.create(
            order=self.other_order,
            provider='manual',
            amount=Decimal('30.00'),
        )

        response = self.client.get(
            reverse(
                'payment-detail',
                kwargs={'reference': payment.reference}
            )
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_unauthenticated_user_cannot_initiate_payment(self):
        self.client.force_authenticate(user=None)

        response = self.initiate_payment()

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )
