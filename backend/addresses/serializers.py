from django.db import transaction

from rest_framework import serializers

from .models import Address


class AddressSerializer(serializers.ModelSerializer):

    class Meta:
        model = Address
        fields = [
            'id',
            'full_name',
            'phone_number',
            'address_line_1',
            'address_line_2',
            'city',
            'state',
            'postal_code',
            'country',
            'is_default',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    @transaction.atomic
    def create(self, validated_data):
        user = validated_data.pop('user', self.context['request'].user)

        if validated_data.get('is_default', False):
            Address.objects.filter(
                user=user,
                is_default=True
            ).update(is_default=False)

        return Address.objects.create(user=user, **validated_data)

    @transaction.atomic
    def update(self, instance, validated_data):
        if validated_data.get('is_default', instance.is_default):
            Address.objects.filter(
                user=instance.user,
                is_default=True
            ).exclude(pk=instance.pk).update(is_default=False)

        return super().update(instance, validated_data)