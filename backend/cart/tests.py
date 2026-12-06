from django.contrib.auth import get_user_model
from decimal import Decimal

from rest_framework import status
from rest_framework.test import APITestCase

from books.models import Category, Book, BookEdition
from cart.models import Cart, CartItem


User = get_user_model()


class CartTests(APITestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            email='carttest@example.com',
            password='TestPassword123!'
        )

        self.client.force_authenticate(user=self.user)

        self.category = Category.objects.create(
            name='Fiction',
            slug='fiction'
        )

        self.book = Book.objects.create(
            title='Test Book',
            category=self.category,
            price=25.00
        )

        self.edition = BookEdition.objects.create(
            book=self.book,
            format='paperback',
            price=25.00,
            stock_quantity=10,
            is_available=True
        )

    def test_user_can_view_cart(self):
        response = self.client.get('/api/cart/')

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertTrue(
            Cart.objects.filter(user=self.user).exists()
        )
    def test_user_can_add_edition(self):
        response = self.client.post(
            '/api/cart/add/',
            {
                'edition_id': self.edition.id,
                'quantity': 2
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

        self.assertTrue(
            CartItem.objects.filter(
                cart__user=self.user,
                edition=self.edition,
                quantity=2
            ).exists()
        )

    def test_user_can_add_edition(self):
        response = self.client.post(
            '/api/cart/add/',
            {
                'edition_id': self.edition.id,
                'quantity': 2
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

        self.assertTrue(
            CartItem.objects.filter(
                cart__user=self.user,
                edition=self.edition,
                quantity=2
            ).exists()
        )

    def test_adding_same_edition_increases_quantity(self):
        self.client.post(
            '/api/cart/add/',
            {
                'edition_id': self.edition.id,
                'quantity': 2
            },
            format='json'
        )

        self.client.post(
            '/api/cart/add/',
            {
                'edition_id': self.edition.id,
                'quantity': 3
            },
            format='json'
        )

        item = CartItem.objects.get(
            cart__user=self.user,
            edition=self.edition
        )

        self.assertEqual(item.quantity, 5)

    def test_cannot_add_more_than_available_stock(self):
        response = self.client.post(
            '/api/cart/add/',
            {
                'edition_id': self.edition.id,
                'quantity': 11
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.assertFalse(
            CartItem.objects.filter(
                cart__user=self.user,
                edition=self.edition
            ).exists()
        )
    
    def test_user_can_update_cart_item(self):
        cart = Cart.objects.create(user=self.user)

        item = CartItem.objects.create(
            cart=cart,
            edition=self.edition,
            quantity=2
        )

        response = self.client.patch(
            f'/api/cart/items/{item.id}/',
            {'quantity': 5},
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        item.refresh_from_db()

        self.assertEqual(item.quantity, 5)
    
    def test_user_can_remove_cart_item(self):
        cart = Cart.objects.create(user=self.user)

        item = CartItem.objects.create(
            cart=cart,
            edition=self.edition,
            quantity=2
        )

        response = self.client.delete(
            f'/api/cart/items/{item.id}/'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertFalse(
            CartItem.objects.filter(id=item.id).exists()
        )

    
    def test_cart_total_calculation(self):
        cart = Cart.objects.create(user=self.user)

        CartItem.objects.create(
            cart=cart,
            edition=self.edition,
            quantity=3
        )

        response = self.client.get('/api/cart/')

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(
            response.data['total'],
            Decimal('75.00')
        )

    def test_unauthenticated_user_cannot_view_cart(self):
        self.client.force_authenticate(user=None)

        response = self.client.get('/api/cart/')

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )


    def test_unauthenticated_user_cannot_add_item(self):
        self.client.force_authenticate(user=None)

        response = self.client.post(
            '/api/cart/add/',
            {
                'edition_id': self.edition.id,
                'quantity': 1
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )

    def test_user_cannot_update_another_users_cart_item(self):
        another_user = User.objects.create_user(
            email='another@example.com',
            password='AnotherPassword123!'
        )

        another_cart = Cart.objects.create(
            user=another_user
        )

        item = CartItem.objects.create(
            cart=another_cart,
            edition=self.edition,
            quantity=2
        )

        response = self.client.patch(
            f'/api/cart/items/{item.id}/',
            {'quantity': 5},
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND
        )

        item.refresh_from_db()

        self.assertEqual(item.quantity, 2)

    def test_user_cannot_delete_another_users_cart_item(self):
        another_user = User.objects.create_user(
            email='another@example.com',
            password='AnotherPassword123!'
        )

        another_cart = Cart.objects.create(
            user=another_user
        )

        item = CartItem.objects.create(
            cart=another_cart,
            edition=self.edition,
            quantity=2
        )

        response = self.client.delete(
            f'/api/cart/items/{item.id}/'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND
        )

        self.assertTrue(
            CartItem.objects.filter(id=item.id).exists()
        )