
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import CustomUser
from addresses.models import Address


class AddressTests(APITestCase):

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

        self.address = Address.objects.create(
            user=self.user,
            full_name='Test Customer',
            phone_number='09123456789',
            address_line_1='Test Street 1',
            address_line_2='Apartment 2',
            city='Tehran',
            state='Tehran',
            postal_code='1234567890',
            country='Iran',
        )

    def test_list_addresses(self):
        response = self.client.get(reverse('address-list'))

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.assertEqual(
            len(response.data['results']),
            Address.objects.filter(user=self.user).count()
        )

    def test_create_address(self):
        response = self.client.post(
            reverse('address-list'),
            {
                'full_name': 'New Customer',
                'phone_number': '09111111111',
                'address_line_1': 'New Street',
                'city': 'Tabriz',
                'postal_code': '9876543210',
                'country': 'Iran',
            },
            format='json'
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(
            Address.objects.filter(
                user=self.user,
                full_name='New Customer'
            ).exists()
        )

    def test_retrieve_address(self):
        response = self.client.get(
            reverse('address-detail', kwargs={'pk': self.address.pk})
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['id'], self.address.id)

    def test_cannot_access_another_users_address(self):
        other_address = Address.objects.create(
            user=self.other_user,
            full_name='Other Customer',
            phone_number='09222222222',
            address_line_1='Other Street',
            city='Shiraz',
            postal_code='1111111111',
            country='Iran',
        )

        response = self.client.get(
            reverse('address-detail', kwargs={'pk': other_address.pk})
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_update_address(self):
        response = self.client.patch(
            reverse('address-detail', kwargs={'pk': self.address.pk}),
            {'city': 'Tabriz'},
            format='json'
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.address.refresh_from_db()
        self.assertEqual(self.address.city, 'Tabriz')

    def test_delete_address(self):
        response = self.client.delete(
            reverse('address-detail', kwargs={'pk': self.address.pk})
        )

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(
            Address.objects.filter(pk=self.address.pk).exists()
        )

    def test_set_default_address(self):
        response = self.client.post(
            reverse(
                'address-set-default',
                kwargs={'pk': self.address.pk}
            )
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.address.refresh_from_db()
        self.assertTrue(self.address.is_default)

    def test_unauthenticated_user_cannot_access_addresses(self):
        self.client.force_authenticate(user=None)

        response = self.client.get(reverse('address-list'))

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )
