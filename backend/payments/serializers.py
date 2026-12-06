from rest_framework import serializers

from .models import Payment


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = [
            'id',
            'reference',
            'order',
            'provider',
            'transaction_id',
            'amount',
            'status',
            'created_at',
            'updated_at',
            'paid_at',
        ]
        read_only_fields = fields


class InitiatePaymentSerializer(serializers.Serializer):
    order_number = serializers.UUIDField()

    provider = serializers.ChoiceField(
        choices=['stripe', 'paypal', 'manual']
    )