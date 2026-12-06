
from rest_framework import serializers

from .models import Cart, CartItem
from books.serializers import BookEditionSerializer
from books.models import BookEdition


class CartItemSerializer(serializers.ModelSerializer):
    edition = BookEditionSerializer(read_only=True)

    class Meta:
        model = CartItem
        fields = [
            'id',
            'edition',
            'quantity',
            'added_at',
        ]
        read_only_fields = fields


class CartSerializer(serializers.ModelSerializer):
    items = CartItemSerializer(many=True, read_only=True)
    total = serializers.SerializerMethodField()

    class Meta:
        model = Cart
        fields = [
            'id',
            'items',
            'total',
            'created_at',
            'updated_at',
        ]
        read_only_fields = fields

    def get_total(self, obj):
        return sum(
            item.edition.price * item.quantity
            for item in obj.items.all()
        )




class AddCartItemSerializer(serializers.Serializer):

    edition_id = serializers.PrimaryKeyRelatedField(
        queryset=BookEdition.objects.all(),
        source='edition'
    )

    quantity = serializers.IntegerField(
        min_value=1,
        default=1
    )


class UpdateCartItemSerializer(serializers.Serializer):

    quantity = serializers.IntegerField(
        min_value=1
    )


class CartItemSerializer(serializers.ModelSerializer):
    edition = BookEditionSerializer(read_only=True)
    subtotal = serializers.SerializerMethodField()

    class Meta:
        model = CartItem
        fields = [
            'id',
            'edition',
            'quantity',
            'subtotal',
            'added_at',
        ]
        read_only_fields = fields

    def get_subtotal(self, obj):
        return obj.edition.price * obj.quantity