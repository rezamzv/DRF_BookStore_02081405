
from django.contrib.auth import get_user_model
from django.urls import reverse

from rest_framework import status
from rest_framework.test import APITestCase

from books.models import Book, BookEdition, Category
from orders.models import Order, OrderItem
from payments.models import Payment
from reviews.models import Review


User = get_user_model()


class ReviewAPITests(APITestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            email='customer@example.com',
            password='TestPassword123!',
        )

        cls.other_user = User.objects.create_user(
            email='other@example.com',
            password='TestPassword123!',
        )

        cls.staff = User.objects.create_user(
            email='staff@example.com',
            password='TestPassword123!',
            is_staff=True,
        )

        cls.category = Category.objects.create(
            name='Fiction',
            slug='fiction',
        )

        cls.book = Book.objects.create(
            title='Test Book',
            description='Test description',
            price=100000,
            category=cls.category,
        )

        cls.edition = BookEdition.objects.create(
            book=cls.book,
            format='paperback',
            price=100000,
            stock_quantity=10,
        )

    def create_delivered_order(self, user=None, payment_status='succeeded'):
        user = user or self.user

        order = Order.objects.create(
            user=user,
            status='delivered',
            stock_deducted=True,
            subtotal=100000,
            total=100000,
        )

        OrderItem.objects.create(
            order=order,
            edition=self.edition,
            book_title=self.book.title,
            edition_format='paperback',
            unit_price=100000,
            quantity=1,
            subtotal=100000,
        )

        Payment.objects.create(
            order=order,
            provider='zarinpal',
            amount=100000,
            status=payment_status,
        )

        return order

    def create_review(self, user=None, status_value='pending'):
        return Review.objects.create(
            book=self.book,
            user=user or self.user,
            rating=5,
            title='Good book',
            comment='I enjoyed reading this book.',
            status=status_value,
        )

    def test_customer_can_create_review(self):
        self.client.force_authenticate(self.user)

        response = self.client.post(
            reverse(
                'review-create',
                kwargs={'book_id': self.book.id},
            ),
            {
                'rating': 5,
                'title': 'Excellent',
                'comment': 'Very useful book.',
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        review = Review.objects.get(
            book=self.book,
            user=self.user,
        )

        self.assertEqual(review.status, 'pending')
        self.assertFalse(review.is_verified_purchase)

    def test_verified_purchase_is_detected(self):
        self.create_delivered_order()
        self.client.force_authenticate(self.user)

        response = self.client.post(
            reverse(
                'review-create',
                kwargs={'book_id': self.book.id},
            ),
            {
                'rating': 4,
                'title': 'Good',
                'comment': 'Worth reading.',
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        review = Review.objects.get(
            book=self.book,
            user=self.user,
        )

        self.assertTrue(review.is_verified_purchase)

    def test_simulated_payment_does_not_verify_purchase(self):
        self.create_delivered_order(
            payment_status='simulated',
        )

        self.client.force_authenticate(self.user)

        response = self.client.post(
            reverse(
                'review-create',
                kwargs={'book_id': self.book.id},
            ),
            {
                'rating': 4,
                'comment': 'Good book.',
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        review = Review.objects.get(
            book=self.book,
            user=self.user,
        )

        self.assertFalse(review.is_verified_purchase)

    def test_undelivered_order_does_not_verify_purchase(self):
        order = self.create_delivered_order()
        order.status = 'processing'
        order.save(update_fields=['status'])

        self.client.force_authenticate(self.user)

        response = self.client.post(
            reverse(
                'review-create',
                kwargs={'book_id': self.book.id},
            ),
            {
                'rating': 4,
                'comment': 'Good book.',
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        review = Review.objects.get(
            book=self.book,
            user=self.user,
        )

        self.assertFalse(review.is_verified_purchase)

    def test_customer_cannot_review_same_book_twice(self):
        self.create_review()
        self.client.force_authenticate(self.user)

        response = self.client.post(
            reverse(
                'review-create',
                kwargs={'book_id': self.book.id},
            ),
            {
                'rating': 4,
                'comment': 'Another review.',
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_unauthenticated_customer_cannot_create_review(self):
        response = self.client.post(
            reverse(
                'review-create',
                kwargs={'book_id': self.book.id},
            ),
            {
                'rating': 4,
                'comment': 'Good book.',
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_rating_must_be_between_one_and_five(self):
        self.client.force_authenticate(self.user)

        response = self.client.post(
            reverse(
                'review-create',
                kwargs={'book_id': self.book.id},
            ),
            {
                'rating': 6,
                'comment': 'Invalid rating.',
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_pending_review_is_not_public(self):
        self.create_review()

        response = self.client.get(
            reverse(
                'book-reviews',
                kwargs={'book_id': self.book.id},
            ),
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 0)

    def test_approved_review_is_public(self):
        self.create_review(status_value='approved')

        response = self.client.get(
            reverse(
                'book-reviews',
                kwargs={'book_id': self.book.id},
            ),
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)

    def test_customer_can_only_see_own_private_reviews(self):
        self.create_review(user=self.user)
        self.create_review(
            user=self.other_user,
            status_value='pending',
        )

        self.client.force_authenticate(self.user)

        response = self.client.get(
            reverse('my-reviews'),
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)

    def test_customer_cannot_edit_another_users_review(self):
        review = self.create_review(user=self.other_user)

        self.client.force_authenticate(self.user)

        response = self.client.patch(
            reverse(
                'review-detail',
                kwargs={'pk': review.id},
            ),
            {'rating': 1},
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_editing_review_resets_moderation(self):
        review = self.create_review(
            status_value='approved',
        )

        self.client.force_authenticate(self.user)

        response = self.client.patch(
            reverse(
                'review-detail',
                kwargs={'pk': review.id},
            ),
            {'rating': 4},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        review.refresh_from_db()

        self.assertEqual(review.rating, 4)
        self.assertEqual(review.status, 'pending')

    def test_customer_cannot_access_staff_review_list(self):
        self.client.force_authenticate(self.user)

        response = self.client.get(
            reverse('staff-review-list'),
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_staff_can_approve_review(self):
        review = self.create_review()

        self.client.force_authenticate(self.staff)

        response = self.client.patch(
            reverse(
                'staff-review-moderate',
                kwargs={'pk': review.id},
            ),
            {
                'status': 'approved',
                'moderation_note': 'Approved.',
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        review.refresh_from_db()

        self.assertEqual(review.status, 'approved')
        self.assertEqual(review.moderated_by, self.staff)

    def test_staff_can_reject_review(self):
        review = self.create_review()

        self.client.force_authenticate(self.staff)

        response = self.client.patch(
            reverse(
                'staff-review-moderate',
                kwargs={'pk': review.id},
            ),
            {
                'status': 'rejected',
                'moderation_note': 'Inappropriate content.',
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        review.refresh_from_db()

        self.assertEqual(review.status, 'rejected')

    def test_book_review_summary_counts_approved_reviews(self):
        self.create_review(status_value='approved')

        response = self.client.get(
            reverse('book-detail', kwargs={'pk': self.book.id}),
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['review_count'], 1)
        self.assertEqual(float(response.data['average_rating']), 5.0)
