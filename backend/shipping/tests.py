
from decimal import Decimal

from django.urls import reverse
from rest_framework.test import APITestCase

from .models import ShippingMethod


class ShippingMethodTests(APITestCase):

    def setUp(self):
        self.active_method = ShippingMethod.objects.create(
            name='Standard Shipping',
            description='Standard delivery',
            cost=Decimal('5.00'),
            estimated_days=3,
            is_active=True,
        )

        self.inactive_method = ShippingMethod.objects.create(
            name='Express Shipping',
            description='Express delivery',
            cost=Decimal('10.00'),
            estimated_days=1,
            is_active=False,
        )

    def test_list_shipping_methods(self):
        response = self.client.get(reverse('shipping-method-list'))

        self.assertEqual(response.status_code, 200)

        method_names = [
            item['name'] for item in response.data['results']
        ]

        self.assertIn('Standard Shipping', method_names)

    def test_inactive_methods_are_not_returned(self):
        response = self.client.get(reverse('shipping-method-list'))

        method_names = [
            item['name'] for item in response.data['results']
        ]

        self.assertNotIn('Express Shipping', method_names)

    def test_shipping_method_fields(self):
        response = self.client.get(reverse('shipping-method-list'))

        method = next(
            item for item in response.data['results']
            if item['name'] == 'Standard Shipping'
        )

        self.assertEqual(Decimal(method['cost']), Decimal('5.00'))
        self.assertEqual(method['estimated_days'], 3)