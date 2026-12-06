from rest_framework import serializers
from .models import ShippingMethod


class ShippingMethodSerializer(serializers.ModelSerializer):
    class Meta:
        model = ShippingMethod
        fields = [
            'id',
            'name',
            'description',
            'cost',
            'estimated_days',
        ]
        read_only_fields = fields