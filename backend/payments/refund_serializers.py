from rest_framework import serializers

from .models import Refund


class RefundCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Refund
        fields = [
            'amount',
            'reason',
            'description',
        ]


class RefundSerializer(serializers.ModelSerializer):
    payment_reference = serializers.UUIDField(
        source='payment.reference',
        read_only=True,
    )
    requested_by_email = serializers.EmailField(
        source='requested_by.email',
        read_only=True,
    )
    reviewed_by_email = serializers.EmailField(
        source='reviewed_by.email',
        read_only=True,
    )

    class Meta:
        model = Refund
        fields = [
            'id',
            'reference',
            'payment',
            'payment_reference',
            'requested_by_email',
            'amount',
            'reason',
            'description',
            'status',
            'reviewed_by_email',
            'staff_note',
            'provider_refund_id',
            'created_at',
            'updated_at',
            'processed_at',
        ]
        read_only_fields = fields


class RefundReviewSerializer(serializers.Serializer):
    staff_note = serializers.CharField(
        required=False,
        allow_blank=True,
    )