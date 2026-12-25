from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase, APIClient


User = get_user_model()


class AnalyticsPermissionTests(APITestCase):

    def setUp(self):
        self.overview_url = reverse('analytics:overview')

        self.customer = User.objects.create_user(
            email='customer@example.com',
            password='TestPassword123!',
            first_name='Regular',
            last_name='Customer',
        )

        self.staff = User.objects.create_user(
            email='staff@example.com',
            password='TestPassword123!',
            first_name='Staff',
            last_name='User',
        )

        self.staff.is_staff = True
        self.staff.save(update_fields=['is_staff'])

    def test_anonymous_user_cannot_access_analytics(self):
        response = self.client.get(self.overview_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_regular_user_cannot_access_analytics(self):
        self.client.force_authenticate(user=self.customer)

        response = self.client.get(self.overview_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_staff_user_can_access_analytics(self):
        self.client.force_authenticate(user=self.staff)

        response = self.client.get(self.overview_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertIn('total_revenue', response.data)
        self.assertIn('total_orders', response.data)
        self.assertIn('average_order_value', response.data)

    def test_invalid_date_range_returns_400(self):
        self.client.force_authenticate(user=self.staff)

        response = self.client.get(
            self.overview_url,
            {
                'start_date': '2026-12-25',
                'end_date': '2026-01-01',
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_invalid_date_format_returns_400(self):
        self.client.force_authenticate(user=self.staff)

        response = self.client.get(
            self.overview_url,
            {'start_date': 'invalid-date'},
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_staff_cannot_modify_analytics(self):
        self.client.force_authenticate(user=self.staff)

        response = self.client.post(
            self.overview_url,
            {},
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )


class AnalyticsEndpointTests(APITestCase):

    def setUp(self):
        self.staff = User.objects.create_user(
            email='analytics@example.com',
            password='TestPassword123!',
            first_name='Analytics',
            last_name='Staff',
        )

        self.staff.is_staff = True
        self.staff.save(update_fields=['is_staff'])

        self.client.force_authenticate(user=self.staff)

    def test_all_analytics_endpoints_return_success(self):
        endpoints = [
            'analytics:overview',
            'analytics:sales',
            'analytics:orders',
            'analytics:products',
            'analytics:inventory',
            'analytics:payments',
            'analytics:customers',
            'analytics:coupons',
            'analytics:reviews',
        ]

        for endpoint in endpoints:
            with self.subTest(endpoint=endpoint):
                response = self.client.get(reverse(endpoint))

                self.assertEqual(
                    response.status_code,
                    status.HTTP_200_OK,
                )

    def test_invalid_product_limit_returns_400(self):
        response = self.client.get(
            reverse('analytics:products'),
            {'limit': 500},
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_invalid_inventory_threshold_returns_400(self):
        response = self.client.get(
            reverse('analytics:inventory'),
            {'low_stock_threshold': -1},
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )