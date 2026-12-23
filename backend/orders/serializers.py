
from rest_framework import serializers

from .models import Order, OrderItem


class OrderItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderItem
        fields = [
            'id',
            'book_title',
            'edition_format',
            'unit_price',
            'quantity',
            'subtotal',
        ]
        read_only_fields = fields


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)

    class Meta:
        model = Order
        fields = [
            'id',
            'order_number',
            'status',
            'items',
            'subtotal',
            'coupon',
            'coupon_code',
            'discount_amount',
            'shipping_cost',
            'total',
            'created_at',
            'updated_at',
            'shipping_full_name',
            'shipping_phone_number',
            'shipping_address_line_1',
            'shipping_address_line_2',
            'shipping_city',
            'shipping_state',
            'shipping_postal_code',
            'shipping_country',
        ]
        read_only_fields = fields


class UpdateOrderStatusSerializer(serializers.ModelSerializer):
    class Meta:
        model = Order
        fields = ['status']
