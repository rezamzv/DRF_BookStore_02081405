from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone

from rest_framework import status
from rest_framework.test import APITestCase

from addresses.models import Address
from books.models import Category, Book, BookEdition
from cart.models import Cart, CartItem
from orders.models import Order, OrderItem
from payments.models import Payment
from shipping.models import ShippingMethod


User = get_user_model()


class OrderTests(APITestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            email='customer@example.com',
            password='TestPassword123!'
        )

        self.other_user = User.objects.create_user(
            email='other@example.com',
            password='TestPassword123!'
        )

        self.staff = User.objects.create_superuser(
            email='staff@example.com',
            password='TestPassword123!'
        )

        self.category = Category.objects.create(
            name='Fiction',
            slug='fiction'
        )

        self.book = Book.objects.create(
            title='Test Book',
            category=self.category,
            price=Decimal('25.00')
        )

        self.edition = BookEdition.objects.create(
            book=self.book,
            format='paperback',
            price=Decimal('25.00'),
            stock_quantity=10,
            is_available=True
        )

        self.cart = Cart.objects.create(user=self.user)

        self.cart_item = CartItem.objects.create(
            cart=self.cart,
            edition=self.edition,
            quantity=2
        )

        self.address = Address.objects.create(
            user=self.user,
            full_name='Test Customer',
            phone_number='09123456789',
            address_line_1='Test Street 1',
            city='Tehran',
            postal_code='1234567890',
            country='Iran',
        )

        self.shipping_method = ShippingMethod.objects.create(
            name='Standard Shipping',
            description='Standard delivery',
            cost=5.00,
            estimated_days=3,
            is_active=True,
        )

    def authenticate(self, user):
        self.client.force_authenticate(user=user)

    def test_checkout_creates_order(self):
        self.authenticate(self.user)

        response = self.client.post(
            reverse('checkout'),
            {
                'address_id': self.address.id,
                'shipping_method_id': self.shipping_method.id,
            }
            
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Order.objects.count(), 1)
        self.assertEqual(OrderItem.objects.count(), 1)

        order = Order.objects.get(user=self.user)

        self.assertEqual(order.subtotal, Decimal('50.00'))
        self.assertEqual(order.shipping_cost, Decimal('5.00'))
        self.assertEqual(order.total, Decimal('55.00'))
        self.assertEqual(order.status, 'pending')

        self.assertTrue(order.stock_deducted)

        self.edition.refresh_from_db()
        self.assertEqual(self.edition.stock_quantity, 8)

        self.assertFalse(
            CartItem.objects.filter(cart=self.cart).exists()
        )

    def test_checkout_empty_cart_fails(self):
        self.cart_item.delete()
        self.authenticate(self.user)

        response = self.client.post(
            reverse('checkout'),
            {
                'address_id': self.address.id,
                'shipping_method_id': self.shipping_method.id,
            }
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Order.objects.count(), 0)

    def test_checkout_insufficient_stock_fails(self):
        self.edition.stock_quantity = 1
        self.edition.save()

        self.authenticate(self.user)

        response = self.client.post(
            reverse('checkout'),
            {
                'address_id': self.address.id,
                'shipping_method_id': self.shipping_method.id,
            }
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Order.objects.count(), 0)

    def test_user_can_view_order_history(self):
        self.authenticate(self.user)

        Order.objects.create(user=self.user)

        response = self.client.get(
            reverse('order-history')
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)

    def test_user_cannot_view_another_users_order(self):
        order = Order.objects.create(user=self.other_user)

        self.authenticate(self.user)

        response = self.client.get(
            reverse(
                'order-detail',
                kwargs={'order_number': order.order_number}
            )
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_user_can_cancel_pending_order(self):
        order = Order.objects.create(user=self.user)

        self.authenticate(self.user)

        response = self.client.post(
            reverse(
                'order-cancel',
                kwargs={'order_number': order.order_number}
            )
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        order.refresh_from_db()
        self.assertEqual(order.status, 'cancelled')

    def test_user_cannot_cancel_processing_order(self):
        order = Order.objects.create(
            user=self.user,
            status='processing'
        )

        self.authenticate(self.user)

        response = self.client.post(
            reverse(
                'order-cancel',
                kwargs={'order_number': order.order_number}
            )
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_staff_can_update_order_status(self):
        order = Order.objects.create(user=self.user)

        self.authenticate(self.staff)

        response = self.client.patch(
            reverse(
                'order-status-update',
                kwargs={'order_number': order.order_number}
            ),
            {'status': 'processing'},
            format='json'
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        order.refresh_from_db()
        self.assertEqual(order.status, 'processing')

    def test_regular_user_cannot_update_order_status(self):
        order = Order.objects.create(user=self.user)

        self.authenticate(self.user)

        response = self.client.patch(
            reverse(
                'order-status-update',
                kwargs={'order_number': order.order_number}
            ),
            {'status': 'processing'},
            format='json'
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_checkout_calculates_shipping_cost(self):
        self.client.force_authenticate(user=self.user)

        response = self.client.post(
            reverse('checkout'),
            {
                'address_id': self.address.id,
                'shipping_method_id': self.shipping_method.id,
            },
            format='json'
        )

        self.assertEqual(response.status_code, 201)

        order = Order.objects.get(user=self.user)

        self.assertEqual(order.subtotal, Decimal('50.00'))
        self.assertEqual(order.shipping_cost, Decimal('5.00'))
        self.assertEqual(order.total, Decimal('55.00'))
        self.assertEqual(
            order.shipping_method,
            self.shipping_method
        )

    def test_checkout_deducts_stock_only_once(self):
        self.authenticate(self.user)

        first_response = self.client.post(
            reverse('checkout'),
            {
                'address_id': self.address.id,
                'shipping_method_id': self.shipping_method.id,
            },
        )

        self.assertEqual(first_response.status_code, status.HTTP_201_CREATED)

        self.edition.refresh_from_db()
        self.assertEqual(self.edition.stock_quantity, 8)

        # The cart is empty, so a second checkout cannot deduct stock again.
        second_response = self.client.post(
            reverse('checkout'),
            {
                'address_id': self.address.id,
                'shipping_method_id': self.shipping_method.id,
            },
        )

        self.assertEqual(
            second_response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.edition.refresh_from_db()
        self.assertEqual(self.edition.stock_quantity, 8)


    def test_cancelling_order_restores_stock(self):
        self.authenticate(self.user)

        checkout_response = self.client.post(
            reverse('checkout'),
            {
                'address_id': self.address.id,
                'shipping_method_id': self.shipping_method.id,
            },
        )

        self.assertEqual(
            checkout_response.status_code,
            status.HTTP_201_CREATED,
        )

        order = Order.objects.get(user=self.user)

        self.edition.refresh_from_db()
        self.assertEqual(self.edition.stock_quantity, 8)

        cancel_response = self.client.post(
            reverse(
                'order-cancel',
                kwargs={'order_number': order.order_number},
            )
        )

        self.assertEqual(
            cancel_response.status_code,
            status.HTTP_200_OK,
        )

        order.refresh_from_db()
        self.edition.refresh_from_db()

        self.assertEqual(order.status, 'cancelled')
        self.assertFalse(order.stock_deducted)
        self.assertEqual(self.edition.stock_quantity, 10)


    def test_cancelling_order_twice_does_not_restore_stock_twice(self):
        self.authenticate(self.user)

        self.client.post(
            reverse('checkout'),
            {
                'address_id': self.address.id,
                'shipping_method_id': self.shipping_method.id,
            },
        )

        order = Order.objects.get(user=self.user)

        first_response = self.client.post(
            reverse(
                'order-cancel',
                kwargs={'order_number': order.order_number},
            )
        )

        second_response = self.client.post(
            reverse(
                'order-cancel',
                kwargs={'order_number': order.order_number},
            )
        )

        self.assertEqual(first_response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            second_response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.edition.refresh_from_db()
        self.assertEqual(self.edition.stock_quantity, 10)


    def test_cannot_cancel_order_with_active_payment(self):
        from payments.models import Payment

        self.authenticate(self.user)

        self.client.post(
            reverse('checkout'),
            {
                'address_id': self.address.id,
                'shipping_method_id': self.shipping_method.id,
            },
        )

        order = Order.objects.get(user=self.user)

        Payment.objects.create(
            order=order,
            provider='zarinpal',
            amount=order.total,
            authority='A000000000000000000000000000123456',
            status='pending',
        )

        response = self.client.post(
            reverse(
                'order-cancel',
                kwargs={'order_number': order.order_number},
            )
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        order.refresh_from_db()
        self.edition.refresh_from_db()

        self.assertEqual(order.status, 'pending')
        self.assertTrue(order.stock_deducted)
        self.assertEqual(self.edition.stock_quantity, 8)

    def test_checkout_sets_reservation_expiration(self):
        self.authenticate(self.user)

        before_checkout = timezone.now()

        response = self.client.post(
            reverse('checkout'),
            {
                'address_id': self.address.id,
                'shipping_method_id': self.shipping_method.id,
            },
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        order = Order.objects.get(user=self.user)

        self.assertIsNotNone(order.reservation_expires_at)

        expected_min = before_checkout + timedelta(minutes=30)
        expected_max = timezone.now() + timedelta(minutes=30)

        self.assertGreaterEqual(
            order.reservation_expires_at,
            expected_min,
        )
        self.assertLessEqual(
            order.reservation_expires_at,
            expected_max,
        )


    def test_expired_order_restores_stock(self):
        self.authenticate(self.user)

        response = self.client.post(
            reverse('checkout'),
            {
                'address_id': self.address.id,
                'shipping_method_id': self.shipping_method.id,
            },
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        order = Order.objects.get(user=self.user)

        Order.objects.filter(pk=order.pk).update(
            reservation_expires_at=timezone.now() - timedelta(minutes=1)
        )

        call_command('expire_order_reservations')

        order.refresh_from_db()
        self.edition.refresh_from_db()

        self.assertEqual(order.status, 'cancelled')
        self.assertFalse(order.stock_deducted)
        self.assertEqual(self.edition.stock_quantity, 10)


    def test_expiring_order_twice_does_not_restore_stock_twice(self):
        self.authenticate(self.user)

        self.client.post(
            reverse('checkout'),
            {
                'address_id': self.address.id,
                'shipping_method_id': self.shipping_method.id,
            },
        )

        order = Order.objects.get(user=self.user)

        Order.objects.filter(pk=order.pk).update(
            reservation_expires_at=timezone.now() - timedelta(minutes=1)
        )

        call_command('expire_order_reservations')
        call_command('expire_order_reservations')

        order.refresh_from_db()
        self.edition.refresh_from_db()

        self.assertEqual(order.status, 'cancelled')
        self.assertFalse(order.stock_deducted)
        self.assertEqual(self.edition.stock_quantity, 10)


    def test_expiration_skips_order_with_active_payment(self):
        self.authenticate(self.user)

        self.client.post(
            reverse('checkout'),
            {
                'address_id': self.address.id,
                'shipping_method_id': self.shipping_method.id,
            },
        )

        order = Order.objects.get(user=self.user)

        Order.objects.filter(pk=order.pk).update(
            reservation_expires_at=timezone.now() - timedelta(minutes=1)
        )

        Payment.objects.create(
            order=order,
            provider='zarinpal',
            amount=order.total,
            authority='A000000000000000000000000000123456',
            status='pending',
        )

        call_command('expire_order_reservations')

        order.refresh_from_db()
        self.edition.refresh_from_db()

        self.assertEqual(order.status, 'pending')
        self.assertTrue(order.stock_deducted)
        self.assertEqual(self.edition.stock_quantity, 8)
