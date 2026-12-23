
from rest_framework import serializers

from .models import Cart, CartItem
from books.serializers import BookEditionSerializer
from books.models import BookEdition
from coupons.services import calculate_coupon_discount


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


class CartSerializer(serializers.ModelSerializer):
    items = CartItemSerializer(many=True, read_only=True)
    subtotal = serializers.SerializerMethodField()
    coupon_code = serializers.SerializerMethodField()
    discount_amount = serializers.SerializerMethodField()
    total = serializers.SerializerMethodField()
    coupon_error = serializers.SerializerMethodField()

    class Meta:
        model = Cart
        fields = [
            'id',
            'items',
            'subtotal',
            'coupon_code',
            'discount_amount',
            'coupon_error',
            'total',
            'created_at',
            'updated_at',
        ]
        read_only_fields = fields

    def get_subtotal(self, obj):
        return sum(
            (
                item.edition.price * item.quantity
                for item in obj.items.all()
            ),
            start=0,
        )

    def _get_discount_result(self, obj):
        if not obj.coupon_id:
            return 0, None

        subtotal = self.get_subtotal(obj)

        try:
            discount = calculate_coupon_discount(
                obj.coupon,
                obj.user,
                subtotal,
            )
            return discount, None
        except Exception as exc:
            detail = getattr(exc, 'detail', str(exc))
            return 0, str(detail)

    def get_coupon_code(self, obj):
        return obj.coupon.code if obj.coupon_id else None

    def get_discount_amount(self, obj):
        discount, _ = self._get_discount_result(obj)
        return discount

    def get_coupon_error(self, obj):
        _, error = self._get_discount_result(obj)
        return error

    def get_total(self, obj):
        subtotal = self.get_subtotal(obj)
        discount, _ = self._get_discount_result(obj)
        return subtotal - discount


class AddCartItemSerializer(serializers.Serializer):
    edition_id = serializers.PrimaryKeyRelatedField(
        queryset=BookEdition.objects.all(),
        source='edition',
    )

    quantity = serializers.IntegerField(
        min_value=1,
        default=1,
    )


class UpdateCartItemSerializer(serializers.Serializer):
    quantity = serializers.IntegerField(min_value=1)


class ApplyCouponSerializer(serializers.Serializer):
    code = serializers.CharField(
        max_length=50,
        trim_whitespace=True,
    )
