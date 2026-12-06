
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.urls import reverse

from rest_framework import status
from rest_framework.test import APITestCase

from books.models import Category, Book, BookEdition
from cart.models import Cart, CartItem
from orders.models import Order, OrderItem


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

    def authenticate(self, user):
        self.client.force_authenticate(user=user)

    def test_checkout_creates_order(self):
        self.authenticate(self.user)

        response = self.client.post(
            reverse('checkout')
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Order.objects.count(), 1)
        self.assertEqual(OrderItem.objects.count(), 1)

        order = Order.objects.get(user=self.user)

        self.assertEqual(order.subtotal, Decimal('50.00'))
        self.assertEqual(order.total, Decimal('50.00'))
        self.assertEqual(order.status, 'pending')

        self.assertFalse(
            CartItem.objects.filter(cart=self.cart).exists()
        )

    def test_checkout_empty_cart_fails(self):
        self.cart_item.delete()
        self.authenticate(self.user)

        response = self.client.post(
            reverse('checkout')
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Order.objects.count(), 0)

    def test_checkout_insufficient_stock_fails(self):
        self.edition.stock_quantity = 1
        self.edition.save()

        self.authenticate(self.user)

        response = self.client.post(
            reverse('checkout')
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
