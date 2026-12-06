from django.contrib.auth import get_user_model

from rest_framework import status
from rest_framework.test import APITestCase

from books.models import Book, Category
from wishlist.models import Wishlist, WishlistItem


User = get_user_model()


class WishlistViewTests(APITestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            email='test@example.com',
            password='TestPassword123!'
        )

        self.client.force_authenticate(user=self.user)

    def test_user_can_view_wishlist(self):
        response = self.client.get('/api/wishlist/')

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertTrue(
            Wishlist.objects.filter(user=self.user).exists()
        )


    def test_user_can_add_book_to_wishlist(self):
        category = Category.objects.create(
            name='Fiction',
            slug='fiction'
        )

        book = Book.objects.create(
            title='Test Book',
            category=category,
            price=19.99
        )

        response = self.client.post(
            '/api/wishlist/add/',
            {'book_id': book.id},
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

        self.assertTrue(
            WishlistItem.objects.filter(
                wishlist__user=self.user,
                book=book
            ).exists()
        )


    def test_user_cannot_add_same_book_twice(self):
        category = Category.objects.create(
            name='Fiction',
            slug='fiction'
        )

        book = Book.objects.create(
            title='Test Book',
            category=category,
            price=19.99
        )

        self.client.post(
            '/api/wishlist/add/',
            {'book_id': book.id},
            format='json'
        )

        response = self.client.post(
            '/api/wishlist/add/',
            {'book_id': book.id},
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(
            WishlistItem.objects.filter(
                wishlist__user=self.user,
                book=book
            ).count(),
            1
        )


    def test_cannot_add_nonexistent_book(self):
        response = self.client.post(
            '/api/wishlist/add/',
            {'book_id': 999999},
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    def test_user_can_remove_book_from_wishlist(self):
        category = Category.objects.create(
            name='Fiction',
            slug='fiction'
        )

        book = Book.objects.create(
            title='Test Book',
            category=category,
            price=19.99
        )

        wishlist = Wishlist.objects.create(user=self.user)

        WishlistItem.objects.create(
            wishlist=wishlist,
            book=book
        )

        response = self.client.delete(
            f'/api/wishlist/remove/{book.id}/'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertFalse(
            WishlistItem.objects.filter(
                wishlist=wishlist,
                book=book
            ).exists()
        )


    def test_user_cannot_remove_book_not_in_wishlist(self):
        response = self.client.delete(
            '/api/wishlist/remove/999999/'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND
        )


    def test_user_cannot_remove_another_users_book(self):
        category = Category.objects.create(
            name='Fiction',
            slug='fiction'
        )

        book = Book.objects.create(
            title='Test Book',
            category=category,
            price=19.99
        )

        another_user = User.objects.create_user(
            email='another@example.com',
            password='AnotherPassword123!'
        )

        another_wishlist = Wishlist.objects.create(
            user=another_user
        )

        WishlistItem.objects.create(
            wishlist=another_wishlist,
            book=book
        )

        response = self.client.delete(
            f'/api/wishlist/remove/{book.id}/'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND
        )

        self.assertTrue(
            WishlistItem.objects.filter(
                wishlist=another_wishlist,
                book=book
            ).exists()
        )

    def test_unauthenticated_user_cannot_view_wishlist(self):
        self.client.force_authenticate(user=None)

        response = self.client.get('/api/wishlist/')

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )

    def test_unauthenticated_user_cannot_add_book(self):
        self.client.force_authenticate(user=None)

        response = self.client.post(
            '/api/wishlist/add/',
            {'book_id': 1},
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )
    def test_unauthenticated_user_cannot_remove_book(self):
        self.client.force_authenticate(user=None)

        response = self.client.delete(
            '/api/wishlist/remove/1/'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )